import { test } from 'node:test'
import assert from 'node:assert/strict'
import { mediaTestBlocker, mediaWebUrl, sameServerAddress } from '../src/mediaServer.ts'

test('browser links keep the external origin, port and proxy prefix', () => {
  const host = 'https://media.example.invalid:8443/library'
  for (const suffix of ['', '/', '/web', '/web/', '/web/index.html']) {
    assert.equal(mediaWebUrl(host + suffix), host + '/web/index.html')
  }
  assert.equal(mediaWebUrl(' nas:8096 '), 'http://nas:8096/web/index.html')
  assert.equal(mediaWebUrl('http://[::1]:8096'), 'http://[::1]:8096/web/index.html')
})

test('credentials, pasted tokens, non-http and malformed links cannot be opened', () => {
  for (const bad of [
    '', 'ftp://media.example.invalid', 'javascript:alert(1)', '//host', 'https:///other', 'https:/missing',
    'http://user:secret@host', 'https://host/?api_key=value', 'https://host/#token',
    'http://host:0', 'https://host:90000', 'http://host/%2E%2E/secret', 'http://host/a b',
  ]) {
    assert.equal(mediaWebUrl(bad), '', bad)
  }
})

test('explain unavailable draft checks without sending credentials to a changed host', () => {
  const saved = 'http://nas:8096/media'
  assert.match(mediaTestBlocker('', saved), /首次配置/)
  assert.match(mediaTestBlocker(saved, ''), /有效/)
  assert.match(mediaTestBlocker(saved, 'https://public.invalid/media'), /新主机/)
  assert.match(mediaTestBlocker(saved, 'http://nas:8096/other'), /路径/)
  assert.match(mediaTestBlocker('https://nas:8920/media', saved), /降级/)
  assert.equal(mediaTestBlocker(saved, 'https://nas:8920/media/'), '')
  assert.equal(mediaTestBlocker(saved, saved), '')
})

test('only spacing and a trailing slash leave the server identity unchanged', () => {
  const host = 'https://media.example.invalid:8920/base'
  assert.equal(sameServerAddress(host, ' ' + host + '/ '), true)
  for (const other of [host + '/new', host.replace('8920', '8443'), host.replace('https', 'http'), '']) {
    assert.equal(sameServerAddress(host, other), false)
  }
})
