// Gene - Dec 30, 2026: Polyfill Web Crypto on older Node runtimes (<19) before launching Vitest
import nodeCrypto from 'node:crypto'

if (!nodeCrypto.getRandomValues && nodeCrypto.webcrypto?.getRandomValues) {
  nodeCrypto.getRandomValues = nodeCrypto.webcrypto.getRandomValues.bind(nodeCrypto.webcrypto)
}
if (!globalThis.crypto && nodeCrypto.webcrypto) {
  globalThis.crypto = nodeCrypto.webcrypto
}

await import('../node_modules/vitest/vitest.mjs')
