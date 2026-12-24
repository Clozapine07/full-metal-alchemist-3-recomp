// White-box regression fixture for the PS2Recomp ELF parser.
// Include the implementation so the internal reachability helper is testable.
// Compile this standalone TU against the compiler dependencies, not the runtime.
#include "elf_parser.cpp"
#include <initializer_list>

bool reachable(std::initializer_list<uint32_t> words) {
    std::vector<uint8_t> bytes;
    for (uint32_t word : words)
        for (unsigned i=0;i<4;++i) bytes.push_back(static_cast<uint8_t>(word >> (8*i)));
    ps2recomp::Section s{};
    s.address=0x100000; s.size=static_cast<uint32_t>(bytes.size()); s.data=bytes.data(); s.isCode=true;
    return HasReachableReturnByControlFlow(s,0);
}
bool check(const char* name, bool actual, bool expected) {
    const bool ok=actual==expected;
    std::cout << (ok?"PASS ":"FAIL ") << name << '\n';
    return ok;
}
int main() {
    constexpr uint32_t jrRa=(31u<<21)|8u, jrT0=(8u<<21)|8u;
    constexpr uint32_t jalrZeroT0=(8u<<21)|9u, jalrZeroRa=(31u<<21)|9u;
    constexpr uint32_t jalrRaT0=(8u<<21)|(31u<<11)|9u;
    bool ok=true;
    ok &= check("ordinary return",reachable({jrRa,0}),true);
    ok &= check("ordinary register jump terminates path",reachable({jrT0,0,jrRa,0}),false);
    ok &= check("linked register call may reach continuation",reachable({jalrRaT0,0,jrRa,0}),true);
    ok &= check("discarded link does not reach adjacent return",reachable({jalrZeroT0,0,jrRa,0}),false);
    ok &= check("discarded link to ra is a return",reachable({jalrZeroRa,0}),true);
    return ok?0:1;
}

