import { parseEnv } from './env'

describe('parseEnv', () => {
  it('reads the API base URL and trims trailing slashes', () => {
    expect(parseEnv({ VITE_API_BASE_URL: 'https://api.example.com//' })).toEqual({
      apiBaseUrl: 'https://api.example.com',
      mapStyleUrl: 'https://tiles.openfreemap.org/styles/positron',
    })
  })

  it('accepts a custom map style', () => {
    const env = parseEnv({
      VITE_API_BASE_URL: 'http://localhost:8000',
      VITE_MAP_STYLE_URL: 'https://maps.example.com/style.json',
    })

    expect(env.mapStyleUrl).toBe('https://maps.example.com/style.json')
  })

  it.each([{}, { VITE_API_BASE_URL: 'not a url' }])('rejects %o', (source) => {
    expect(() => parseEnv(source)).toThrow(/VITE_API_BASE_URL/)
  })
})
