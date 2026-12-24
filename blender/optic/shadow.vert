#version 330
uniform mat4 shadowM;
in vec3 point;
void main(){
    gl_Position=shadowM*vec4(point,1.);
}
