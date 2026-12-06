// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Browser WebAuthn Level 2/3 encoding helpers and navigator.credentials wrappers.
 * JA: ブラウザ WebAuthn API 向けの Base64URL 相互変換およびクレデンシャル作成・取得ラッパー。
 */

export interface WebAuthnRegistrationResult {
  id: string
  rawId: string
  clientDataJSON: string
  attestationObject: string
  transports: string[]
}

export interface WebAuthnAssertionResult {
  id: string
  rawId: string
  clientDataJSON: string
  authenticatorData: string
  signature: string
  userHandle: string | null
}

/**
 * EN: Convert binary buffer bytes into an unpadded Base64URL string.
 * JA: ArrayBuffer / Uint8Array をパディング無しの Base64URL 文字列へ変換する。
 */
export function bufferToBase64Url(buffer: ArrayBuffer | Uint8Array): string {
  const bytes = buffer instanceof Uint8Array ? buffer : new Uint8Array(buffer)
  let binary = ''
  for (let i = 0; i < bytes.byteLength; i += 1) {
    binary += String.fromCharCode(bytes[i])
  }
  return btoa(binary).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/g, '')
}

/**
 * EN: Decode a padded or unpadded Base64URL string back into an ArrayBuffer.
 * JA: Base64URL 文字列を WebAuthn ブラウザ API 用の ArrayBuffer へ復号する。
 */
export function base64UrlToBuffer(value: string): ArrayBuffer {
  const norm = value.replace(/-/g, '+').replace(/_/g, '/')
  const padLen = (4 - (norm.length % 4)) % 4
  const padded = norm + '='.repeat(padLen)
  const binary = atob(padded)
  const bytes = new Uint8Array(binary.length)
  for (let i = 0; i < binary.length; i += 1) {
    bytes[i] = binary.charCodeAt(i)
  }
  return bytes.buffer
}

/**
 * EN: Check whether the current browser context satisfies WebAuthn requirements (secure origin + PublicKeyCredential).
 * JA: 現在のブラウザコンテキストが WebAuthn の要件（セキュアオリジンと PublicKeyCredential）を満たすか判定する。
 */
export function isWebAuthnSupported(): boolean {
  if (typeof window === 'undefined') return false
  return Boolean(
    window.isSecureContext
      && typeof window.PublicKeyCredential !== 'undefined'
      && typeof navigator !== 'undefined'
      && navigator.credentials
      && typeof navigator.credentials.create === 'function'
      && typeof navigator.credentials.get === 'function',
  )
}

/**
 * EN: Invoke browser navigator.credentials.create() with server-issued options and serialize response payloads.
 * JA: サーバー発行オプションを用いて navigator.credentials.create() を呼び出し、送信用ペイロードへ直列化する。
 */
export async function createPasskeyCredential(options: Record<string, any>): Promise<WebAuthnRegistrationResult> {
  if (!isWebAuthnSupported()) {
    throw new Error('WEBAUTHN_UNSUPPORTED')
  }

  const publicKey: PublicKeyCredentialCreationOptions = {
    challenge: base64UrlToBuffer(String(options.challenge || '')),
    rp: options.rp,
    user: {
      id: base64UrlToBuffer(String(options.user?.id || '')),
      name: String(options.user?.name || ''),
      displayName: String(options.user?.displayName || options.user?.name || ''),
    },
    pubKeyCredParams: Array.isArray(options.pubKeyCredParams) ? options.pubKeyCredParams : [],
    timeout: typeof options.timeout === 'number' ? options.timeout : 60000,
    attestation: (options.attestation || 'none') as AttestationConveyancePreference,
    authenticatorSelection: options.authenticatorSelection,
    excludeCredentials: Array.isArray(options.excludeCredentials)
      ? options.excludeCredentials.map((item: any) => ({
          type: 'public-key' as const,
          id: base64UrlToBuffer(String(item.id || '')),
        }))
      : [],
  }

  const cred = (await navigator.credentials.create({ publicKey })) as PublicKeyCredential | null
  if (!cred) {
    throw new Error('WEBAUTHN_CANCELLED')
  }
  const attResp = cred.response as AuthenticatorAttestationResponse
  const transports =
    typeof attResp.getTransports === 'function' ? attResp.getTransports() : []

  return {
    id: cred.id,
    rawId: bufferToBase64Url(cred.rawId),
    clientDataJSON: bufferToBase64Url(attResp.clientDataJSON),
    attestationObject: bufferToBase64Url(attResp.attestationObject),
    transports: Array.isArray(transports) ? transports : [],
  }
}

/**
 * EN: Invoke browser navigator.credentials.get() with server-issued options and serialize assertion payloads.
 * JA: サーバー発行オプションを用いて navigator.credentials.get() を呼び出し、検証用アサーションへ直列化する。
 */
export async function getPasskeyAssertion(options: Record<string, any>): Promise<WebAuthnAssertionResult> {
  if (!isWebAuthnSupported()) {
    throw new Error('WEBAUTHN_UNSUPPORTED')
  }

  const publicKey: PublicKeyCredentialRequestOptions = {
    challenge: base64UrlToBuffer(String(options.challenge || '')),
    rpId: typeof options.rpId === 'string' ? options.rpId : undefined,
    timeout: typeof options.timeout === 'number' ? options.timeout : 60000,
    userVerification: (options.userVerification || 'required') as UserVerificationRequirement,
    ...(Array.isArray(options.allowCredentials) && options.allowCredentials.length > 0
      ? {
          allowCredentials: options.allowCredentials.map((item: any) => ({
            type: 'public-key' as const,
            id: base64UrlToBuffer(String(item.id || '')),
          })),
        }
      : {}),
  }

  const cred = (await navigator.credentials.get({ publicKey })) as PublicKeyCredential | null
  if (!cred) {
    throw new Error('WEBAUTHN_CANCELLED')
  }
  const assertResp = cred.response as AuthenticatorAssertionResponse

  return {
    id: cred.id,
    rawId: bufferToBase64Url(cred.rawId),
    clientDataJSON: bufferToBase64Url(assertResp.clientDataJSON),
    authenticatorData: bufferToBase64Url(assertResp.authenticatorData),
    signature: bufferToBase64Url(assertResp.signature),
    userHandle: assertResp.userHandle ? bufferToBase64Url(assertResp.userHandle) : null,
  }
}
