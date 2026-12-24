"use strict"
const fs=require("node:fs")
const decoder=require("../../web/assets/vendor/meshopt_decoder.js")
async function decode(){
  const src=fs.readFileSync(process.argv[2])
  if(src.toString("utf8",0,4)!=="glTF" || src.readUInt32LE(8)!==src.length)throw new Error("GLB header")
  const end=20+src.readUInt32LE(12)
  const gltf=JSON.parse(src.toString("utf8",20,end))
  const meshdata=src.subarray(end+8)
  const decoded=Buffer.alloc(gltf.buffers[1].byteLength)
  await decoder.ready
  for(const view of gltf.bufferViews){
    if(view.buffer===0)continue
    const info=view.extensions.EXT_meshopt_compression
    if(!info || view.byteLength!==info.count*info.byteStride || info.buffer!==0)throw new Error("mesh view")
    const data=meshdata.subarray(info.byteOffset,info.byteOffset+info.byteLength)
    const dest=decoded.subarray(view.byteOffset,view.byteOffset+view.byteLength)
    decoder.decodeGltfBuffer(dest,info.count,info.byteStride,data,info.mode,info.filter)
  }
  fs.writeFileSync(process.argv[3],decoded,{flag:"wx"})
}
decode().catch(err=>{console.error(String(err));process.exitCode=1})
