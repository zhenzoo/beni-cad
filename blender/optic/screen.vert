#version 330
out vec2 uv;
void main(){
    vec2 t=vec2((gl_VertexID<<1)&2,gl_VertexID&2);
    uv=t;
    gl_Position=vec4(t*2.-1.,0.,1.);
}
