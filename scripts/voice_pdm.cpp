#include <vector>
#include <algorithm>
#include <cmath>
#include <cstdint>
#ifdef _WIN32
#define OUT __declspec(dllexport)
#else
#define OUT
#endif

extern "C" OUT int modulate(const double*signal,int length,const int*pos,uint8_t*output){
    double memory[3][5]={};
    int flags=0;
    uint32_t seed=3791387;
    for(int j=0;j<3;j++){
        if(pos[j]<0||pos[j]>3||(flags&(1<<pos[j])))return -2;
        flags|=(1<<pos[j]);
    }
    for(int i=0;i<length;i++){
        for(int n=0;n<64;n++){
            uint8_t word=0;
            for(int j=0;j<3;j++){
                double t=(n+.5*(pos[j]&1))/64.;
                double x=signal[i*3+j]*(1.-t)+signal[std::min(i+1,length-1)*3+j]*t;
                if(std::abs(x)>.42||!std::isfinite(x))return -1;
                seed^=seed<<13;seed^=seed>>17;seed^=seed<<5;
                double e=(static_cast<double>(seed)/4294967296.-.5)*.003;
                double input=x;
                for(int k=0;k<5;k++)input-=memory[j][k];
                int bit=input+e>=0;
                double residual=input-(2.*bit-1.);
                for(int k=0;k<5;k++){
                    double high=residual+memory[j][k];
                    memory[j][k]=.817*high-residual;
                    residual=high;
                }
                if(!std::isfinite(residual)||std::abs(residual)>5.)return -3;
                word|=bit<<pos[j];
            }
            output[i*64+n]=word;
        }
    }
    return flags;
}

extern "C" OUT int demodulate(const uint8_t*input,int length,const int*pos,const double*coeff,int size,double*output){
    if(size%2!=1)return -2;
    int center=size/2;
    std::vector<double> lut(16*size*3);
    for(int j=0;j<3;j++){
        if(pos[j]<0||pos[j]>3)return -3;
        for(int w=0;w<16;w++)for(int k=0;k<size;k++)lut[(w*size+k)*3+j]=coeff[k]*(2.*((w>>pos[j])&1)-1.);
    }
    for(int i=0;i<length;i++){
        double a=0.,b=0.,c=0.;
        for(int k=0;k<size;k++){
            int n=i*64+k-center;
            if(n<0||n>=64*length)continue;
            uint8_t bits=input[n];
            if(bits>=16)return -1;
            const double*tab=lut.data()+(bits*size+k)*3;
            a+=tab[0];b+=tab[1];c+=tab[2];
        }
        output[3*i]=a;output[3*i+1]=b;output[3*i+2]=c;
    }
    return 0;
}
