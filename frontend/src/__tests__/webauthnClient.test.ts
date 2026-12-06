// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Unit tests for browser WebAuthn Base64URL encoding utilities and navigator.credentials wrappers.
 * JA: WebAuthn 向け Base64URL 変換ユーティリティおよび navigator.credentials ラッパーの単体テスト。
 */

import { afterEach, describe, expect, it, vi } from 'vitest'
import {
  base64UrlToBuffer,
  bufferToBase64Url,
  createPasskeyCredential,
  getPasskeyAssertion,
  isWebAuthnSupported,
} from '@/lib/webauthnClient'

describe('webauthnClient helpers', () => {
  const origSecure = window.isSecureContext
  const origPubKeyCred = (window as any).PublicKeyCredential
  const origCreds = navigator.credentials

  afterEach(() => {
    Object.defineProperty(window, 'isSecureContext', { value: origSecure, configurable: true })
    Object.defineProperty(window, 'PublicKeyCredential', { value: origPubKeyCred, configurable: true })
    Object.defineProperty(navigator, 'credentials', { value: origCreds, configurable: true })
    vi.restoreAllMocks()
  })

  it('roundtrips ArrayBuffer to unpadded Base64URL', () => {
    const src = new Uint8Array([0xfb, 0xff, 0x00, 0x10, 0x42])
    const encoded = bufferToBase64Url(src)
    expect(encoded).not.toContain('=')
    expect(encoded).not.toContain('+')
    expect(encoded).not.toContain('/')
    const decoded = new Uint8Array(base64UrlToBuffer(encoded))
    expect(Array.from(decoded)).toEqual(Array.from(src))
  })

  it('detects WebAuthn capability accurately and wraps create/get calls', async () => {
    Object.defineProperty(window, 'isSecureContext', { value: false, configurable: true })
    expect(isWebAuthnSupported()).toBe(false)

    const fakeCreate = vi.fn().mockResolvedValue({
      id: 'cred-1',
      rawId: new Uint8Array([1, 2]).buffer,
      response: {
        clientDataJSON: new Uint8Array([3, 4]).buffer,
        attestationObject: new Uint8Array([5, 6]).buffer,
        getTransports: () => ['internal'],
      },
    })
    const fakeGet = vi.fn().mockResolvedValue({
      id: 'cred-1',
      rawId: new Uint8Array([1, 2]).buffer,
      response: {
        clientDataJSON: new Uint8Array([7, 8]).buffer,
        authenticatorData: new Uint8Array([9, 10]).buffer,
        signature: new Uint8Array([11, 12]).buffer,
        userHandle: null,
      },
    })

    Object.defineProperty(window, 'isSecureContext', { value: true, configurable: true })
    Object.defineProperty(window, 'PublicKeyCredential', { value: function PublicKeyCredential() {}, configurable: true })
    Object.defineProperty(navigator, 'credentials', {
      value: { create: fakeCreate, get: fakeGet },
      configurable: true,
    })

    expect(isWebAuthnSupported()).toBe(true)

    const reg = await createPasskeyCredential({
      challenge: bufferToBase64Url(new Uint8Array([20, 21])),
      rp: { id: 'localhost', name: 'SectorTail' },
      user: { id: bufferToBase64Url(new Uint8Array([1])), name: 'admin', displayName: 'Admin' },
      pubKeyCredParams: [{ type: 'public-key', alg: -7 }],
    })
    expect(reg.id).toBe('cred-1')
    expect(reg.transports).toEqual(['internal'])

    const assertion = await getPasskeyAssertion({
      challenge: bufferToBase64Url(new Uint8Array([22, 23])),
      rpId: 'localhost',
    })
    expect(assertion.id).toBe('cred-1')
    expect(assertion.userHandle).toBeNull()
  })
})
