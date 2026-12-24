from drive_fit import WORK,read,manifold,mf,np,json

def cut():
    file=WORK/"ears03/story/yawcap.npz"
    parts={}
    levels={"Head_Yaw_Cup":57.38,"Head_Yaw_Shaft":57.38}
    for r,v,i,b in read("swivel02"):
        k=r["id"]
        if k not in levels:continue
        whole=manifold(v,i)
        cut=whole^mf.Manifold.cube((90,90,levels[k])).translate((-45.,-45.,0.))
        if cut.status()!=mf.Error.NoError or not 0.<cut.volume()<whole.volume() or len(cut.decompose())!=1:raise ArithmeticError(k)
        partial=cut.to_mesh64()
        parts[k+"v"]=np.asarray(partial.vert_properties)[:,:3]
        parts[k+"i"]=np.asarray(partial.tri_verts)
        print(k,whole.volume(),cut.volume())
    if len(parts)!=4:raise LookupError(parts.keys())
    np.savez(file,**parts,cad=json.loads((WORK/"swivel02/assembly.json").read_text("utf8"))["sha256"])

if __name__=="__main__":cut()
