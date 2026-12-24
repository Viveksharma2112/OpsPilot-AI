// A broken upstream SSE response must close downstream, so EventSource can reconnect.
export function configureSseProxy(proxy) {
  proxy.on('proxyRes', (upstream, request, response) => {
    if (!request.url?.split('?')[0].endsWith('/events')) return;
    const disconnect = () => { if (!response.destroyed) response.destroy(); };
    upstream.on('aborted', disconnect);
    upstream.on('error', disconnect);
    upstream.on('close', () => { if (!upstream.complete) disconnect(); });
  });
}
