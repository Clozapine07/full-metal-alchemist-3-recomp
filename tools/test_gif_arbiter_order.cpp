#include "runtime/gs/ps2_gif_arbiter.h"
#include <array>
#include <cstdint>
#include <cstring>
#include <iostream>
#include <initializer_list>
#include <vector>

struct Packet { GifPathId path; uint8_t id; bool hl = false; bool image = false; };

static bool check(const char *name, std::initializer_list<Packet> input,
                  std::initializer_list<uint8_t> expected)
{
    std::vector<uint8_t> observed;
    GifArbiter arbiter([&](const uint8_t *data, uint32_t size) {
        if (size == 16) observed.push_back(data[0]);
    });
    for (const auto &packet : input)
    {
        std::array<uint8_t, 16> bytes{};
        const uint64_t lowTag = uint64_t(packet.id) | (uint64_t(packet.image ? 2 : 0) << 58);
        std::memcpy(bytes.data(), &lowTag, sizeof(lowTag));
        arbiter.submit(packet.path, bytes.data(), static_cast<uint32_t>(bytes.size()), packet.hl);
    }
    arbiter.drain();
    const bool ok = observed == std::vector<uint8_t>(expected) && arbiter.empty();
    std::cout << (ok ? "PASS " : "FAIL ") << name << ":";
    for (auto n : observed) std::cout << ' ' << unsigned(n);
    std::cout << '\n';
    return ok;
}

int main()
{
    using P = GifPathId;
    bool ok = true;
    ok &= check("DIRECTHL then DIRECT preserves PATH2 FIFO", {{P::Path2,1,true},{P::Path2,2},{P::Path3,3,false,true}}, {3,1,2});
    ok &= check("PATH3 retains FIFO; queued IMAGE cannot jump normal packet", {{P::Path3,4},{P::Path3,5,false,true},{P::Path2,6,true}}, {6,4,5});
    ok &= check("PATH1 priority with PATH3 IMAGE and mixed PATH2", {{P::Path3,7,false,true},{P::Path2,8,true},{P::Path2,9},{P::Path1,10}}, {10,7,8,9});
    ok &= check("ordinary DIRECT retains priority over IMAGE", {{P::Path3,11,false,true},{P::Path2,12}}, {12,11});
    ok &= check("DIRECTHL waits on head IMAGE then precedes normal", {{P::Path3,13,false,true},{P::Path3,14},{P::Path2,15,true}}, {13,15,14});
    return ok ? 0 : 1;
}

