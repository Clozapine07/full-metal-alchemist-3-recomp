// White-box test of the generic ELF parser's code-pointer inference.
// Build with the parser's include paths and compiler libraries.
#include "elf_parser.cpp"
#include <initializer_list>

bool consumed(std::initializer_list<uint32_t> words, uint32_t reg) {
    std::vector<uint8_t> bytes;
    for (uint32_t word : words)
        for (unsigned i=0;i<4;++i) bytes.push_back(static_cast<uint8_t>(word >> (8*i)));
    ps2recomp::Section section{};
    section.address=0x100000; section.size=static_cast<uint32_t>(bytes.size());
    section.data=bytes.data(); section.isCode=true;
    return IsConsumedAsCodePointerInControlFlow(section,0,1u<<reg,0,section.size);
}
bool check(const char* name, bool actual, bool expected) {
    const bool ok=actual==expected;
    std::cout << (ok?"PASS ":"FAIL ") << name << '\n';
    return ok;
}
int main() {
    constexpr uint32_t jrT0=(8u<<21)|8u, jrRa=(31u<<21)|8u;
    constexpr uint32_t jumpT0=(8u<<21)|9u, jumpRa=(31u<<21)|9u;
    constexpr uint32_t callT0=(8u<<21)|(31u<<11)|9u;
    constexpr uint32_t storeS0=(0x2bu<<26)|(29u<<21)|(16u<<16);
    bool ok=true;
    ok &= check("linked JALR is call",IsCallInstruction(callT0),true);
    ok &= check("discarded-link JALR is not call",IsCallInstruction(jumpT0),false);
    ok &= check("JR target is consumed",consumed({jrT0,0},8),true);
    ok &= check("discarded-link target is consumed",consumed({jumpT0,0},8),true);
    ok &= check("linked call preserves s0 for following store",consumed({callT0,0,storeS0,jrRa,0},16),true);
    ok &= check("JR cannot reach adjacent store",consumed({jrT0,0,storeS0,jrRa,0},16),false);
    ok &= check("discarded link cannot reach adjacent store",consumed({jumpT0,0,storeS0,jrRa,0},16),false);
    ok &= check("return is not a callback argument consumer",consumed({jrRa,0},4),false);
    ok &= check("discarded-link return is not a callback argument consumer",consumed({jumpRa,0},4),false);
    return ok?0:1;
}

