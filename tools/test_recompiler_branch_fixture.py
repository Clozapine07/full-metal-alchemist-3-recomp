"""Exercise PS2Recomp-generated branch control flow using an original synthetic ELF.

Uses a deliberately small register/PC/dispatch shim, not the real PS2 runtime.
Run in a Visual Studio x64 developer prompt (cl on PATH). No game data read.
"""
import argparse
import json
import re
import shutil
import subprocess
import tempfile
from pathlib import Path
from test_recompiler_gp_fixture import ENTRY, fixture_elf, iword

SHIM = r'''
#pragma once
#include <cstdint>
struct R5900Context {
    uint64_t r[32]{};
    uint32_t pc=0, branch_pc=0;
    bool in_delay_slot=false;
};
class PS2Runtime {
public:
    enum class GuestBranchKind { IndirectCall, IndirectJump, Return };
    uint32_t target=0, callPc=0, continuation=0, observedPc=0;
    unsigned calls=0;
    GuestBranchKind kind{};
    bool accept=true;
    bool dispatchGuestBranch(uint8_t*, R5900Context* c, uint32_t t, uint32_t p, uint32_t next, GuestBranchKind k, const char*) {
        ++calls; target=t; callPc=p; continuation=next; kind=k; observedPc=c->pc;
        if (k==GuestBranchKind::IndirectJump) return false;
        if (accept) c->pc=next;
        return accept;
    }
};
'''
MACROS = r'''
#pragma once
#include "ps2_runtime.h"
#define GPR_U64(c,ridx) ((c)->r[ridx])
#define GPR_U32(c,ridx) (static_cast<uint32_t>((c)->r[ridx]))
#define ADD32(a,b) (static_cast<uint32_t>((a)+(b)))
#define SET_GPR_S32(c,idx,v) do { if ((idx)!=0) (c)->r[idx]=static_cast<uint64_t>(static_cast<int64_t>(static_cast<int32_t>(v))); } while(0)
#define SET_GPR_U32(c,idx,v) do { if ((idx)!=0) (c)->r[idx]=static_cast<uint32_t>(v); } while(0)
'''
HARNESS = r'''
#include <iostream>
#include "ps2_runtime.h"
#include "ps2_recompiled_functions.h"
using Fn = void(*)(uint8_t*, R5900Context*, PS2Runtime*);
bool report(const char* name, bool ok) { std::cout << (ok?"PASS ":"FAIL ") << name << '\n'; return ok; }
bool conditional(const char* name, Fn fn, uint32_t input, uint32_t expectedReg, uint32_t expectedResult) {
    R5900Context c{}; PS2Runtime runtime; c.r[4]=input; c.r[31]=0x200000;
    fn(nullptr,&c,&runtime);
    return report(name, c.r[4]==expectedReg && c.r[2]==expectedResult && c.pc==0x200000 && !c.in_delay_slot && runtime.calls==0);
}
bool computed(bool accept) {
    R5900Context c{}; PS2Runtime runtime; c.pc=0x100038; c.r[5]=0x300000; c.r[31]=0x200000; runtime.accept=accept;
    computed_call_0x100038(nullptr,&c,&runtime);
    return report(accept?"JALR accepted dispatch":"JALR rejected dispatch", runtime.calls==1 && runtime.target==0x300000 && runtime.observedPc==0x300000 && runtime.callPc==0x100038 && runtime.continuation==0x100040 && runtime.kind==PS2Runtime::GuestBranchKind::IndirectCall && c.r[5]==0x300004 && c.r[6]==0x100040 && !c.in_delay_slot && c.r[2]==(accept?1u:0u) && c.pc==(accept?0x200000u:0x300000u));
}
bool resume_computed() {
    R5900Context c{}; PS2Runtime runtime; c.pc=0x100038; c.r[5]=0x300000; c.r[31]=0x200000;
    runtime.accept=false;
    computed_call_0x100038(nullptr,&c,&runtime);
    const bool deferred=runtime.calls==1 && c.pc==0x300000 && c.r[5]==0x300004 && c.r[6]==0x100040 && c.r[2]==0;
    // Simulate the dispatcher completing the deferred callee and returning to its link.
    c.pc=runtime.continuation;
    runtime.accept=true;
    computed_call_0x100038(nullptr,&c,&runtime);
    return report("JALR continuation re-entry does not repeat dispatch or delay slot", deferred && runtime.calls==1 && c.r[5]==0x300004 && c.r[6]==0x100040 && c.r[2]==1 && c.pc==0x200000 && !c.in_delay_slot);
}
int main() {
    bool ok=true;
    ok &= conditional("BEQ taken samples before delay",branch_normal_0x100000,0,1,1);
    ok &= conditional("BEQ not taken executes delay",branch_normal_0x100000,1,2,11);
    ok &= conditional("BEQL taken executes delay",branch_likely_0x100018,0,1,1);
    ok &= conditional("BEQL not taken annuls delay",branch_likely_0x100018,1,1,11);
    R5900Context c{}; PS2Runtime runtime; c.r[31]=0x200000;
    return_delay_0x100030(nullptr,&c,&runtime);
    ok &= report("JR captures target before modifying delay slot", c.pc==0x200000 && c.r[31]==0x200004 && !c.in_delay_slot);
    ok &= computed(true);
    ok &= computed(false);
    ok &= resume_computed();
    R5900Context noLink{}; PS2Runtime jumpRuntime; noLink.pc=0x10004c; noLink.r[5]=0x300000; noLink.r[31]=0x200000;
    no_link_0x10004c(nullptr,&noLink,&jumpRuntime);
    ok &= report("JALR to zero register dispatches as jump without synthetic return", jumpRuntime.calls==1 && jumpRuntime.kind==PS2Runtime::GuestBranchKind::IndirectJump && jumpRuntime.continuation==0 && noLink.pc==0x300000 && noLink.r[5]==0x300004 && noLink.r[31]==0x200000 && noLink.r[0]==0 && noLink.r[2]==0 && !noLink.in_delay_slot);
    return ok?0:1;
}
'''


def run(command, root, timeout=60):
    result = subprocess.run(command, cwd=root, capture_output=True, text=True, errors='replace', timeout=timeout)
    print(result.stdout, end='')
    if result.stderr:
        print(result.stderr, end='')
    if result.returncode != 0:
        raise SystemExit(result.returncode)
    return result.stdout + result.stderr


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--compiler', type=Path, required=True)
    parser.add_argument('--cxx', default='cl.exe', help='MSVC C++ compiler (developer environment required)')
    args = parser.parse_args()
    compiler = args.compiler.resolve(strict=True)
    cxx = shutil.which(args.cxx)
    if not cxx:
        parser.error('MSVC cl.exe unavailable; run in x64 developer environment')
    blocks = [
        ('branch_normal', [iword(4,4,0,2),iword(9,4,4,1),iword(9,2,2,10),iword(9,2,2,1),0x03e00008,0]),
        ('branch_likely', [iword(0x14,4,0,2),iword(9,4,4,1),iword(9,2,2,10),iword(9,2,2,1),0x03e00008,0]),
        ('return_delay', [0x03e00008,iword(9,31,31,4)]),
        ('computed_call', [(5<<21)|(6<<11)|9,iword(9,5,5,4),iword(9,2,2,1),0x03e00008,0]),
        ('no_link', [(5<<21)|9,iword(9,5,5,4),iword(9,2,2,1),0x03e00008,0]),
    ]
    with tempfile.TemporaryDirectory(prefix='ps2recomp-branch-') as directory:
        root=Path(directory)
        words=[];rows=['Name,Start,End,Size']
        for name, block in blocks:
            start=ENTRY+len(words)*4;size=len(block)*4
            rows.append(f'{name},0x{start:x},0x{start+size:x},{size}');words.extend(block)
        (root/'fixture.elf').write_bytes(fixture_elf(words)[0])
        (root/'functions.csv').write_text('\n'.join(rows)+'\n',encoding='ascii')
        config='[general]\n'+'\n'.join(f'{k} = {json.dumps((root/v).as_posix())}' for k,v in [('input','fixture.elf'),('output','generated'),('ghidra_output','functions.csv')])+'\nsingle_file_output = false\noutput_worker_threads = 1\npatch_syscalls = false\npatch_cache = false\npatch_cop0 = false\nstubs = []\nskip = []\n'
        (root/'fixture.toml').write_text(config,encoding='utf-8')
        report=run([str(compiler), str(root/'fixture.toml')], root, 30)
        if not re.search(r'Unhandled instructions:\s*0\b', report):
            raise SystemExit('zero unhandled instructions not verified')
        for name, data in [('ps2_runtime.h',SHIM),('ps2_runtime_macros.h',MACROS),('ps2_syscalls.h','#pragma once\n'),('ps2_stubs.h','#pragma once\n'),('harness.cpp',HARNESS)]:
            (root/name).write_text(data,encoding='utf-8')
        sources=[p for p in (root/'generated').glob('*.cpp') if any(p.name.startswith(n+'_') for n,_ in blocks)]
        if len(sources)!=len(blocks):
            raise SystemExit('missing or unexpected fixture translation unit')
        run([cxx,'/nologo','/EHsc','/std:c++20','/I',str(root),'/I',str(root/'generated'),str(root/'harness.cpp'),*[str(p) for p in sources],'/Fe:branch_test.exe'], root)
        run([str(root/'branch_test.exe')], root, 10)
        print('BRANCH_FIXTURE_PASS')


if __name__ == '__main__':
    main()
