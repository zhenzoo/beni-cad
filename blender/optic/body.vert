#version 330
uniform mat4 eye;
uniform mat4 model;
uniform vec4 lens;
uniform vec2 clipD;
in vec3 point;
in vec3 face;
out vec3 smoothNormal;
out vec3 local;
out vec3 vrel;
void main(){
    vec4 p=eye*model*vec4(point,1.);
    vrel=p.xyz;
    smoothNormal=mat3(eye)*mat3(model)*face;
    local=point;
    float w=lens.x-p.z;
    gl_Position=vec4(lens.y*vec2(.5625*p.x,p.y)+lens.zw*w,clipD.x*w-clipD.y,w);
}
