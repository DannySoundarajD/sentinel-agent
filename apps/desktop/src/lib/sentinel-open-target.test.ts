import { describe, expect, it } from 'vitest'

import {
  normalizeSentinelOpenString,
  pathFromSentinelDeepLink,
  pathFromOpenDeepLink,
  resolveSentinelOpenPath
} from './sentinel-open-target'

describe('normalizeSentinelOpenString', () => {
  it('accepts hash-router paths and strips a leading hash', () => {
    expect(normalizeSentinelOpenString('/index-network/intent/1')).toBe('/index-network/intent/1')
    expect(normalizeSentinelOpenString('#/index-network/intent/1')).toBe('/index-network/intent/1')
  })

  it('maps plugin-scoped sentinel:// deep links to the same path', () => {
    expect(normalizeSentinelOpenString('sentinel://index-network/intent/1')).toBe('/index-network/intent/1')
    expect(normalizeSentinelOpenString('sentinel://index-network/intent/1?focus=true')).toBe(
      '/index-network/intent/1?focus=true'
    )
  })

  it('maps sentinel://open/… deep links by stripping the open host', () => {
    expect(normalizeSentinelOpenString('sentinel://open/index-network/intent/1')).toBe('/index-network/intent/1')
    expect(normalizeSentinelOpenString('sentinel://open/settings/plugins')).toBe('/settings/plugins')
  })

  it('rejects reserved sentinel kinds and unsafe paths', () => {
    expect(normalizeSentinelOpenString('sentinel://blueprint/morning-brief')).toBeNull()
    expect(normalizeSentinelOpenString('sentinel://plugin/install')).toBeNull()
    expect(normalizeSentinelOpenString('https://example.com/x')).toBeNull()
    expect(normalizeSentinelOpenString('/../etc/passwd')).toBeNull()
    expect(normalizeSentinelOpenString('index-network')).toBeNull()
  })
})

describe('resolveSentinelOpenPath', () => {
  it('merges structured path + params', () => {
    expect(resolveSentinelOpenPath({ path: '/index-network/intent/1', params: { focus: 'true' } })).toBe(
      '/index-network/intent/1?focus=true'
    )
  })

  it('resolves href the same as a bare string', () => {
    expect(resolveSentinelOpenPath({ href: 'sentinel://index-network/intent/1' })).toBe('/index-network/intent/1')
  })
})

describe('pathFromSentinelDeepLink', () => {
  it('builds the navigate path from a plugin-scoped deep-link payload', () => {
    expect(pathFromSentinelDeepLink('index-network', 'intent/1')).toBe('/index-network/intent/1')
  })

  it('builds the navigate path from sentinel://open/… payloads', () => {
    expect(pathFromOpenDeepLink('index-network/intent/1')).toBe('/index-network/intent/1')
    expect(pathFromSentinelDeepLink('open', 'agent/42')).toBe('/agent/42')
  })

  it('ignores reserved kinds', () => {
    expect(pathFromSentinelDeepLink('blueprint', 'morning-brief')).toBeNull()
    expect(pathFromSentinelDeepLink('plugin', 'install')).toBeNull()
  })
})
