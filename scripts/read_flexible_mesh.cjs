const fs=require("fs")
const decoder=require("../web/assets/vendor/meshopt_decoder.js")
const source=fs.readFileSync(process.argv[2])
const parts=JSON.parse(fs.readFileSync(0,"utf8"))
const n=source.readUInt32LE(12)
const doc=JSON.parse(source.subarray(20,n+20).toString("utf8"))
const bin=source.subarray(n+28)

async function unpack(){
    await decoder.ready
    const out={}
    for(const name of parts){
        const node=doc.nodes.find(v=>v.name===name)
        const list=doc.meshes[node.mesh].primitives
        if(list.length!==1 || node.rotation || node.matrix)throw Error("frame "+name)
        const a=doc.accessors[list[0].attributes.POSITION]
        const view=doc.bufferViews[a.bufferView]
        const e=view.extensions.EXT_meshopt_compression
        if(a.componentType!==5122 || a.type!=="VEC3" || a.normalized || e.mode!=="ATTRIBUTES" || e.count!==a.count || e.buffer!==0)throw Error("vertex packet "+name)
        const data=Buffer.alloc(e.byteStride*e.count)
        decoder.decodeGltfBuffer(data,e.count,e.byteStride,bin.subarray(e.byteOffset,e.byteOffset+e.byteLength),e.mode,e.filter)
        const p=new Int16Array(e.count*3)
        for(let i=0;i<e.count;i++){
            for(let c=0;c<3;c++)p[i*3+c]=data.readInt16LE((a.byteOffset||0)+i*e.byteStride+c*2)
        }
        out[name]={position:Buffer.from(p.buffer).toString("base64"),scale:node.scale,translation:node.translation,min:a.min,max:a.max}
    }
    process.stdout.write(JSON.stringify(out))
}
unpack().catch(e=>{console.error(e.stack);process.exitCode=1})
