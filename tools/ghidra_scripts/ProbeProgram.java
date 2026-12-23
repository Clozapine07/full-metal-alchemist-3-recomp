// Diagnostic only: reports memory-block permissions, decoded-instruction density
// and function-body sizes in the current program. No mutation.
// @category PS2Recomp
import ghidra.app.script.GhidraScript;
import ghidra.program.model.address.Address;
import ghidra.program.model.listing.Function;
import ghidra.program.model.listing.FunctionIterator;
import ghidra.program.model.listing.Instruction;
import ghidra.program.model.mem.MemoryBlock;

public class ProbeProgram extends GhidraScript {
    @Override
    public void run() throws Exception {
        println("PROGRAM=" + currentProgram.getName());

        println("MEMORY_BLOCKS");
        for (MemoryBlock block : currentProgram.getMemory().getBlocks()) {
            println(String.format("  %-24s %s-%s R=%b W=%b X=%b init=%b",
                block.getName(), block.getStart(), block.getEnd(),
                block.isRead(), block.isWrite(), block.isExecute(), block.isInitialized()));
        }

        long lo = 0x100000L;
        long hi = 0x32b480L;
        Address start = toAddr(lo);
        Address end = toAddr(hi);
        int decoded = 0;
        int firstUndecodedAt = -1;
        long addr = lo;
        while (addr < hi) {
            Address a = toAddr(addr);
            int len = getInstructionAt(a) != null ? getInstructionAt(a).getLength() : 0;
            if (len == 0) {
                // walk byte-wise to the next defined instruction
                Address next = getAddressFactory().getDefaultAddressSpace().getAddress(addr + 4);
                if (getInstructionAt(next) != null) {
                    addr += 4;
                    continue;
                }
                if (firstUndecodedAt < 0) {
                    firstUndecodedAt = (int) addr;
                }
                addr += 4;
                continue;
            }
            decoded++;
            addr += len;
        }
        println("DECODE_SWEEP");
        println("  instructions_decoded=" + decoded + " of approx " + ((hi - lo) / 4));
        println("  first_undecoded_vaddr=" + (firstUndecodedAt < 0 ? "none"
            : String.format("0x%08X", firstUndecodedAt)));

        println("LISTING_0x100080_0x1000A0");
        for (long a = 0x100080L; a < 0x1000A0L; a += 4) {
            Instruction ins = getInstructionAt(toAddr(a));
            println(String.format("  0x%08X  %s", a, ins == null ? "<undefined>" : ins.toString()));
        }

        FunctionIterator it = currentProgram.getFunctionManager().getFunctions(true);
        int fnCount = 0;
        int tiny = 0;
        long total = 0;
        while (it.hasNext()) {
            Function f = it.next();
            fnCount++;
            long n = f.getBody().getNumAddresses();
            total += n;
            if (n <= 8) {
                tiny++;
            }
        }
        println("FUNCTIONS");
        println("  count=" + fnCount + " bodies<=8bytes=" + tiny + " total_body_bytes=" + total);
        Function entry = currentProgram.getFunctionManager().getFunctionAt(toAddr(0x100008L));
        println("  entry_body=" + (entry == null ? "<none>"
            : entry.getBody().getMinAddress() + ".." + entry.getBody().getMaxAddress()));
    }
}
