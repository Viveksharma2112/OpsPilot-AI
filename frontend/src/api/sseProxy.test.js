import { EventEmitter } from 'node:events';
import { expect, it, vi } from 'vitest';
import { configureSseProxy } from '../../sseProxy';

it.each(['aborted', 'error', 'close'])('closes a broken SSE downstream on upstream %s', event => {
  const proxy = new EventEmitter();
  configureSseProxy(proxy);
  const upstream = new EventEmitter();
  upstream.complete = false;
  const response = { destroyed: false, destroy: vi.fn(() => { response.destroyed = true; }) };
  proxy.emit('proxyRes', upstream, { url: '/api/v1/incidents/test/events' }, response);
  upstream.emit(event);
  upstream.emit('close');
  expect(response.destroy).toHaveBeenCalledTimes(1);
});

it('leaves normal HTTP and completed SSE responses alone', () => {
  const proxy = new EventEmitter();
  configureSseProxy(proxy);
  const response = { destroy: vi.fn() };
  const ordinary = new EventEmitter();
  proxy.emit('proxyRes', ordinary, { url: '/api/v1/health' }, response);
  expect(ordinary.listenerCount('close')).toBe(0);
  const complete = new EventEmitter();
  complete.complete = true;
  proxy.emit('proxyRes', complete, { url: '/api/v1/incidents/test/events' }, response);
  complete.emit('close');
  expect(response.destroy).not.toHaveBeenCalled();
});
