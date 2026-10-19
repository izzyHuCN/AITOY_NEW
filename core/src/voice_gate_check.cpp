#include "hybrid/voice_gate.hpp"

#include <cstdio>

#define CHECK(value) do {if(!(value)){std::fprintf(stderr,"failed line %d\n",__LINE__);return 1;}}while(false)

int main() {
    {
        hybrid::VoiceGate gate;
        CHECK(gate.accept(1,1000,-1,1)==0);
        CHECK(gate.accept(100,249,-1,2)==0);
        CHECK(gate.accept(100,900,850,2)==0);
        CHECK(gate.accept(100,366,-1,3)==100);
        CHECK(gate.accept(1,849,-1,4)==0);
        CHECK(gate.accept(1,926,-1,5)==1);
        CHECK(gate.accept(2,900,-1,30000006)==0);
        CHECK(gate.accept(99,999,-1,7)==0);
        CHECK(gate.accept(1,1001,-1,8)==0);
    }
    {
        hybrid::VoiceGate gate;
        CHECK(gate.accept(100,300,-1,1000)==0);
        CHECK(gate.accept(100,300,-1,2000000)==100);
    }
    {
        hybrid::VoiceGate gate;
        CHECK(gate.accept(100,300,-1,1000)==0);
        CHECK(gate.accept(100,300,-1,4000000)==0);
        CHECK(gate.accept(100,300,-1,7000001)==0);
    }
    {
        hybrid::VoiceGate gate;
        CHECK(gate.accept_unwindowed(3,900,-1)==3);
        CHECK(gate.accept_unwindowed(3,700,-1)==0);
        CHECK(gate.accept_unwindowed(100,999,-1)==0);
    }
    {
        hybrid::VoiceGate gate;
        gate.configure(400,200,3000,900,60);
        CHECK(gate.wake_single()==400 && gate.question()==900 && gate.window_s()==60);
        CHECK(gate.accept(100,399,-1,1)==0);
        CHECK(gate.accept(100,400,-1,2)==100);
        CHECK(gate.accept(1,899,-1,3)==0);
        CHECK(gate.accept(1,900,-1,4)==1);
        CHECK(gate.accept(4,900,-1,60000005)==0);
        gate.configure(-5,5000,-1,2000,0);
        CHECK(gate.wake_single()==400 && gate.question()==900 && gate.window_s()==60);
        CHECK(gate.accept(100,400,-1,60000010)==100);
    }
    {
        hybrid::VoiceGate gate;
        gate.arm(40000000);
        CHECK(gate.accept(7,850,-1,40000001)==7);
        CHECK(gate.accept(2,900,-1,100000000)==0);
    }
    std::puts("voice gate checks passed");
    return 0;
}
