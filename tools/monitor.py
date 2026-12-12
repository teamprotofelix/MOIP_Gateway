"""Bounded, unauthenticated HTTPS entry-page probes. No body reads or cookies."""
import http.client
import ipaddress
import socket
import ssl
import time
from urllib.parse import urlsplit, urljoin
from datetime import datetime, timezone

class PolicyError(ValueError):
    pass

def endpoint(url):
    try:
        p=urlsplit(url); port=p.port
    except ValueError as exc:
        raise PolicyError('malformed endpoint') from exc
    if (p.scheme!='https' or not p.hostname or p.username is not None or p.password is not None
        or port not in (None,443) or p.query or p.fragment or '\\' in url
        or any(c.isspace() or ord(c)<32 for c in url) or p.hostname=='localhost'):
        raise PolicyError('unsafe endpoint')
    try:
        ipaddress.ip_address(p.hostname)
    except ValueError:
        if '.' not in p.hostname or not p.hostname.isascii(): raise PolicyError('unsafe host')
    else:
        raise PolicyError('literal addresses forbidden')
    return p

def public_addresses(host):
    results=socket.getaddrinfo(host,443,type=socket.SOCK_STREAM)
    ips=list(dict.fromkeys(r[4][0] for r in results))
    if not ips: raise socket.gaierror('no addresses')
    for ip in ips:
        a=ipaddress.ip_address(ip)
        if not a.is_global or a.is_multicast or a.is_reserved or getattr(a,'ipv4_mapped',None):
            raise PolicyError('non-public DNS result')
    return sorted(ips,key=lambda ip: ipaddress.ip_address(ip).version)

class PinnedHTTPS(http.client.HTTPSConnection):
    def __init__(self,host,ip,timeout):
        super().__init__(host,443,timeout=timeout,context=ssl.create_default_context())
        self.ip=ip
    def connect(self):
        raw=socket.create_connection((self.ip,443),self.timeout)
        try:
            self.sock=self._context.wrap_socket(raw,server_hostname=self.host)
        except BaseException:
            raw.close()
            raise

def certificate(cert):
    expires=datetime.fromtimestamp(ssl.cert_time_to_seconds(cert['notAfter']),timezone.utc)
    issuer=' / '.join(str(v)[:120] for group in cert.get('issuer',()) for k,v in group if k in ('commonName','organizationName'))[:240]
    return {'state':'verified','expiresAt':expires.isoformat(),'issuer':issuer}

def allowed_redirect(original,current,location):
    try:
        target=urljoin(current,location)
    except ValueError as exc:
        raise PolicyError('malformed redirect') from exc
    p=endpoint(target); src=endpoint(original)
    if p.hostname!=src.hostname or (p.path or '/').rstrip('/')!=(src.path or '/').rstrip('/'):
        raise PolicyError('redirect not approved')
    return target

def probe(target):
    start=time.monotonic(); deadline=start+target['timeoutSeconds']; current=target['endpoint']
    cert={'state':'unknown','expiresAt':None,'issuer':None}
    redirects=0
    try:
        for _ in range(6):
            p=endpoint(current); ips=public_addresses(p.hostname)
            remaining=deadline-time.monotonic()
            if remaining<=0: raise TimeoutError()
            conn=PinnedHTTPS(p.hostname,ips[0],remaining)
            try:
                conn.connect()
                cert=certificate(conn.sock.getpeercert())
                conn.sock.settimeout(max(.001,deadline-time.monotonic()))
                conn.request('GET',p.path or '/',headers={'User-Agent':'MOIP-Gateway-Service-Observatory/0.7','Accept':'text/html,*/*;q=0.1','Connection':'close'})
                response=conn.getresponse()
                code=response.status
                if time.monotonic()>deadline: raise TimeoutError()
                if code in (301,302,303,307,308):
                    loc=response.getheader('Location')
                    if not loc or redirects>=5: raise PolicyError('redirect limit')
                    current=allowed_redirect(target['endpoint'],current,loc); redirects+=1
                    continue
                return {'httpStatus':code,'responseMs':round((time.monotonic()-start)*1000),'error':None,'redirects':redirects,'certificate':cert,'finalUrl':current}
            finally:
                conn.close()
    except ssl.SSLError:
        error='tls'; cert={'state':'error','expiresAt':None,'issuer':None}
    except socket.gaierror: error='dns'
    except TimeoutError: error='timeout'
    except PolicyError: error='policy'
    except (OSError,http.client.HTTPException): error='connection'
    return {'httpStatus':None,'responseMs':None,'error':error,'redirects':redirects,'certificate':cert,'finalUrl':None}

def classify(result,target):
    code=result['httpStatus']; error=result['error']
    if error: return 'unavailable' if error in ('dns','timeout','connection','tls') else 'unknown'
    if code in target['expectedStatusCodes']: return 'degraded' if result['responseMs']>target['slowThresholdMs'] else 'reachable'
    if code in (401,403): return 'restricted'
    if code==429: return 'rate_limited'
    if code is not None and 500<=code<=599: return 'unavailable'
    return 'unknown'

def observe(target,probe_fn=probe):
    result=probe_fn(target); attempts=1
    if classify(result,target)=='unavailable':
        result=probe_fn(target); attempts=2
    return dict(result,monitorId=target['monitorId'],status=classify(result,target),attempts=attempts,observedAt=datetime.now(timezone.utc).isoformat())
