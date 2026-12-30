// Gene - Dec 30, 2026: Multi-language client snippet generator and route parameter parser for Studio API Reference
export const CODEGEN_TARGETS = [
  { id: 'curl', label: 'cURL' },
  { id: 'fetch', label: 'JS fetch' },
  { id: 'csharp', label: 'C# HttpClient' },
  { id: 'dart', label: 'Flutter Dart' },
  { id: 'python', label: 'Python httpx' },
  { id: 'powershell', label: 'PowerShell' }
]

export function extractRoutePlaceholders(route) {
  const raw = String(route || '')
  const out = []
  const seen = new Set()
  const re = /\{([^{}]+)\}/g
  let match
  while ((match = re.exec(raw)) !== null) {
    const token = match[1].trim().replace(/^\*/, '').replace(/\?$/, '')
    const [namePart, typePart] = token.split(':')
    const name = (namePart || '').trim()
    if (name && !seen.has(name.toLowerCase())) {
      seen.add(name.toLowerCase())
      out.push({ name, type: (typePart || 'string').trim() })
    }
  }
  return out
}

function normalizeDisplayRoute(route) {
  return String(route || '/').replace(/\{([^{}:]+):[^{}]+\}/g, '<$1>').replace(/\{([^{}]+)\}/g, '<$1>')
}

function sampleBodyObject(endpoint) {
  const raw = String(endpoint?.sample_request || '').trim()
  if (raw) {
    try {
      return { text: JSON.stringify(JSON.parse(raw), null, 2), hasBody: true }
    } catch {
      return { text: raw, hasBody: true }
    }
  }
  const fields = Array.isArray(endpoint?.body_fields) ? endpoint.body_fields : []
  if (!fields.length) return { text: '', hasBody: false }
  const obj = {}
  for (const f of fields) {
    if (!f?.name) continue
    const t = String(f.type || 'string').toLowerCase()
    if (t.includes('int') || t.includes('long') || t.includes('decimal') || t.includes('double')) obj[f.name] = 0
    else if (t.includes('bool')) obj[f.name] = false
    else if (t.includes('[]') || t.startsWith('list<')) obj[f.name] = []
    else obj[f.name] = f.default || `<${f.name}>`
  }
  return { text: JSON.stringify(obj, null, 2), hasBody: true }
}

function buildHeadersMap(endpoint) {
  const headers = {}
  const auth = String(endpoint?.auth_mode || 'jwt')
  if (auth === 'jwt') {
    headers.Authorization = 'Bearer <JWT_TOKEN>'
  } else if (auth === 'custom_auth') {
    headers['X-API-Key'] = '<API_KEY>'
  }
  const params = Array.isArray(endpoint?.params) ? endpoint.params : []
  for (const p of params) {
    if ((p?.in || '') === 'header' && p.name && p.name.toLowerCase() !== 'authorization') {
      headers[p.name] = p.default || `<${p.name}>`
    }
  }
  return headers
}

function buildQuerySuffix(endpoint) {
  const params = Array.isArray(endpoint?.params) ? endpoint.params : []
  const qParams = params.filter((p) => (p?.in || '') === 'query' && p.name)
  if (!qParams.length) return ''
  const pairs = qParams.slice(0, 4).map((p) => `${encodeURIComponent(p.name)}=${encodeURIComponent(p.default || `<${p.name}>`)}`)
  return `?${pairs.join('&')}`
}

export function generateApiSnippet(endpoint, target = 'curl', baseUrl = '') {
  if (!endpoint) return ''
  const method = String(endpoint.http_method || 'GET').toUpperCase()
  const host = (baseUrl || '').trim().replace(/\/+$/, '') || 'https://<api-host>'
  const path = normalizeDisplayRoute(endpoint.route)
  const query = buildQuerySuffix(endpoint)
  const fullUrl = `${host}${path.startsWith('/') ? '' : '/'}${path}${query}`

  if (method === 'SIGNALR') {
    return `// SignalR Hub endpoint: ${host}${path}\nconst connection = new signalR.HubConnectionBuilder()\n  .withUrl("${host}${path}", { accessTokenFactory: () => "<JWT_TOKEN>" })\n  .withAutomaticReconnect()\n  .build();\nawait connection.start();`
  }

  if (target === 'curl' && String(endpoint.curl_example || '').trim()) {
    return endpoint.curl_example
  }

  const headers = buildHeadersMap(endpoint)
  const { text: bodyText, hasBody } = sampleBodyObject(endpoint)
  const sendBody = hasBody && ['POST', 'PUT', 'PATCH', 'DELETE'].includes(method)
  if (sendBody && !headers['Content-Type']) {
    headers['Content-Type'] = 'application/json'
  }

  if (target === 'curl') {
    const lines = [`curl -X ${method} "${fullUrl}"`]
    for (const [k, v] of Object.entries(headers)) {
      lines.push(`  -H "${k}: ${v}"`)
    }
    if (sendBody) {
      lines.push(`  -d '${bodyText.replace(/'/g, "'\\''")}'`)
    }
    return lines.join(' \\\n')
  }

  if (target === 'fetch') {
    const hdrEntries = Object.entries(headers)
      .map(([k, v]) => `    '${k}': '${v}'`)
      .join(',\n')
    const bodyProp = sendBody ? `,\n  body: JSON.stringify(${bodyText.split('\n').join('\n  ')})` : ''
    return `const response = await fetch('${fullUrl}', {\n  method: '${method}',\n  headers: {\n${hdrEntries}\n  }${bodyProp}\n});\nconst data = await response.json();`
  }

  if (target === 'csharp') {
    const lines = [
      `using var request = new HttpRequestMessage(HttpMethod.${method[0] + method.slice(1).toLowerCase()}, "${fullUrl}");`
    ]
    for (const [k, v] of Object.entries(headers)) {
      if (k === 'Content-Type') continue
      lines.push(`request.Headers.TryAddWithoutValidation("${k}", "${v}");`)
    }
    if (sendBody) {
      const escaped = bodyText.replace(/"/g, '""')
      lines.push(`request.Content = new StringContent(@"\n${escaped}", System.Text.Encoding.UTF8, "application/json");`)
    }
    lines.push('using var response = await httpClient.SendAsync(request);')
    lines.push('var json = await response.Content.ReadAsStringAsync();')
    return lines.join('\n')
  }

  if (target === 'dart') {
    const hdrLines = Object.entries(headers)
      .map(([k, v]) => `      '${k}': '${v}',`)
      .join('\n')
    const dataArg = sendBody ? `\n  data: ${bodyText.split('\n').join('\n  ')},` : ''
    return `final response = await dio.request(\n  '${path}${query}',${dataArg}\n  options: Options(\n    method: '${method}',\n    headers: {\n${hdrLines}\n    },\n  ),\n);`
  }

  if (target === 'python') {
    const hdrJson = JSON.stringify(headers, null, 4)
    const bodyArg = sendBody ? `,\n        content=${JSON.stringify(bodyText)}` : ''
    return `import httpx\n\nwith httpx.Client(timeout=15.0) as client:\n    resp = client.request(\n        "${method}",\n        "${fullUrl}",\n        headers=${hdrJson.split('\n').join('\n        ')}${bodyArg}\n    )\n    resp.raise_for_status()\n    print(resp.json())`
  }

  // Gene - Dec 30, 2026: PowerShell Invoke-RestMethod
  const psHeaders = Object.entries(headers)
    .map(([k, v]) => `  '${k}' = '${v}'`)
    .join('\n')
  const psBody = sendBody ? `\n$body = @'\n${bodyText}\n'@\n` : ''
  const bodyParam = sendBody ? " -Body $body -ContentType 'application/json'" : ''
  return `$headers = @{\n${psHeaders}\n}${psBody}\nInvoke-RestMethod -Method ${method} -Uri '${fullUrl}' -Headers $headers${bodyParam}`
}
