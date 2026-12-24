#include <cmath>
#include <algorithm>
#if defined(_WIN32)
#define LIB __declspec(dllexport)
#else
#define LIB
#endif
using std::max;
using std::min;
struct V { double x,y,z;
    V operator+(V a)const{return {x+a.x,y+a.y,z+a.z};}
    V operator*(double a)const{return {x*a,y*a,z*a};}
    double len2()const{return x*x+y*y+z*z;}
    double dot(V a)const{return x*a.x+y*a.y+z*a.z;}
    V unit()const{return *this*(1./std::sqrt(len2()));}
};
inline double shape(const double*s,double q,double &slope){
    double ir=s[1];
    double t=q*ir;
    double u=min(t,1.);
    double v=s[2]+u*(s[3]+u*(s[4]+u*s[5]));
    double der=(1.-u)*(s[3]+u*(2.*s[4]+3.*u*s[5]))-v;
    slope=2.*ir*der;
    return s[0]+(1.-u)*v+(t-u)*der;
}
extern "C" LIB void trace(int n,int m,const double*shapes,const double*input,double*out){
    for(int j=0;j<n;j++,input+=6){
        V p{input[0],input[1],input[2]};
        V d=V{input[3],input[4],input[5]}.unit();
        for(int l=0;l<m;l++,out+=11){
            const double*s=shapes+l*7;
            double dx=std::copysign(max(.08,std::abs(d.x)),d.x);
            double k=(s[0]+s[2]-p.x)/dx;
            double slope=0.;
            V a;
            for(int it=0;it<10;it++){
                a=p+d*k;
                double f=shape(s,a.y*a.y+a.z*a.z,slope)-a.x;
                if(std::abs(f)<1.e-12)break;
                double df=d.x-slope*(a.y*d.y+a.z*d.z);
                k+=std::copysign(1.,dx)*max(-3.,min(3.,f/max(.09,std::copysign(1.,dx)*df)));
            }
            a=p+d*k;
            double gap=shape(s,a.y*a.y+a.z*a.z,slope)-a.x;
            auto normal=V{1.,-slope*a.y,-slope*a.z}.unit();
            if(dx<0.)normal=normal*(-1.);
            double incidence=normal.dot(d);
            double u=s[6];
            double rad=1.-u*u*(1.-incidence*incidence);
            double c=rad>.0001?std::sqrt(rad):.01+rad*2.;
            V after=d*u+normal*(c-u*incidence);
            d=after.unit();
            p=a;
            out[0]=p.x;out[1]=p.y;out[2]=p.z;
            out[3]=d.x;out[4]=d.y;out[5]=d.z;
            out[6]=incidence; out[7]=rad;out[8]=gap;out[9]=k;out[10]=slope;
        }
    }
}
