import { afterEach, expect, test, vi } from 'vitest'
import { uploadVideo } from '../lib/api'

afterEach(() => vi.unstubAllGlobals())

test('cancelling before the transfer starts sends nothing', async () => {
  const send = vi.fn()
  vi.stubGlobal('fetch', vi.fn(async () => new Response('{}', { status: 200 })))
  vi.stubGlobal('XMLHttpRequest', class {
    upload = {}
    open() {}
    setRequestHeader() {}
    send = send
  })
  const controller = new AbortController()
  controller.abort()
  await expect(uploadVideo(new File(['x'], 'a.mp4'), '', () => {}, controller.signal)).rejects.toThrow('cancelled')
  expect(send).not.toHaveBeenCalled()
})
