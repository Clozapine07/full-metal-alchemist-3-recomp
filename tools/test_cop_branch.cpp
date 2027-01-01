// Generic ELF-parser branch classifier and reachability test; no game inputs.
#include "elf_parser.cpp"
#include <initializer_list>
bool reach(std::initializer_list<uint32_t> words) {
    std::vector<uint8_t> data;
    for (uint32_t w: words) for (unsigned i=0;i<4;i++) data.push_back(static_cast<uint8_t>(w>>(8*i)));
    ps2recomp::Section s{}; s.address=0x100000; s.size=static_cast<uint32_t>(data.size()); s.data=data.data(); s.isCode=true;
    return HasReachableReturnByControlFlow(s,0);
}
bool check(const char* name,bool actual,bool expected) {
    bool ok=actual==expected; std::cout<<(ok?"PASS ":"FAIL ")<<name<<'\n'; return ok;
}
int main() {
    constexpr auto bc1t=(0x11u<<26)|(8u<<21)|(1u<<16)|3u;
    constexpr auto bc1fl=(0x11u<<26)|(8u<<21)|(2u<<16)|3u;
    constexpr auto bc2t=(0x12u<<26)|(8u<<21)|(1u<<16)|3u;
    constexpr auto bc2tl=(0x12u<<26)|(8u<<21)|(3u<<16)|3u;
    constexpr auto cop1Nonbranch=(0x11u<<26)|(16u<<21);
    constexpr auto cop2Nonbranch=(0x12u<<26)|(16u<<21);
    constexpr uint32_t jrRa=(31u<<21)|8u,jrT0=(8u<<21)|8u;
    bool ok=true;
    ok &= check("BC1T conditional",IsConditionalBranch(bc1t),true);
    ok &= check("BC1FL likely",IsLikelyBranch(bc1fl),true);
    ok &= check("BC2T control transfer",IsControlTransfer(bc2t),true);
    ok &= check("BC2TL likely",IsLikelyBranch(bc2tl),true);
    ok &= check("BC1T taken path reaches return",reach({bc1t,0,jrT0,0,jrRa,0}),true);
    ok &= check("BC2TL taken path reaches return",reach({bc2tl,0,jrT0,0,jrRa,0}),true);
    ok &= check("COP1 arithmetic not transfer",IsControlTransfer(cop1Nonbranch),false);
    ok &= check("COP2 arithmetic not transfer",IsControlTransfer(cop2Nonbranch),false);
    ok &= check("BC1T ordinary not likely",IsLikelyBranch(bc1t),false);
    return ok?0:1;
}

