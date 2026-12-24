const localFetch=globalThis.fetch
globalThis.fetch=async (input,...args)=>{
  const url=String(input?.url??input)
  if (/^https?:/i.test(url)) throw new Error("offline probe")
  return localFetch(input,...args)
}
