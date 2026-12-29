// Diagnostic only: scans every instruction in the program for a store (sb/sh/sw/sd/sq)
// whose immediate displacement operand equals a given decimal offset (default 144 = 0x90),
// and prints the containing function plus the 6 instructions immediately before it, so an
// OR-immediate-8 (bit 0x08 set) pattern can be spotted even without a preceding AND/mask-clear.
// Read-only with respect to the program.
// @category PS2Recomp
import ghidra.app.script.GhidraScript;
import ghidra.program.model.address.Address;
import ghidra.program.model.listing.Function;
import ghidra.program.model.listing.Instruction;
import ghidra.program.model.listing.InstructionIterator;
import ghidra.program.model.scalar.Scalar;

public class FindOffsetWriters extends GhidraScript {
    @Override
    public void run() throws Exception {
        String[] args = getScriptArgs();
        long targetOffset = args.length > 0 ? Long.decode(args[0]) : 144L;
        println("=== STORES WITH DISPLACEMENT = " + targetOffset + " (0x" + Long.toHexString(targetOffset) + ") ===");

        int count = 0;
        InstructionIterator it = currentProgram.getListing().getInstructions(true);
        while (it.hasNext()) {
            Instruction insn = it.next();
            String mnem = insn.getMnemonicString();
            if (!(mnem.equals("sb") || mnem.equals("sh") || mnem.equals("sw")
                    || mnem.equals("sd") || mnem.equals("sq"))) {
                continue;
            }
            boolean matches = false;
            for (int i = 0; i < insn.getNumOperands(); i++) {
                Object[] opObjs = insn.getOpObjects(i);
                for (Object o : opObjs) {
                    if (o instanceof Scalar) {
                        Scalar s = (Scalar) o;
                        if (s.getSignedValue() == targetOffset || s.getUnsignedValue() == targetOffset) {
                            matches = true;
                        }
                    }
                }
            }
            if (!matches) {
                continue;
            }
            Address at = insn.getAddress();
            Function fn = getFunctionContaining(at);
            println("--- at=0x" + at + " fn=" + (fn == null ? "<none>" : fn.getName())
                    + " entry=0x" + (fn == null ? "?" : fn.getEntryPoint()) + " ---");
            println("  " + insn.toString());
            // print up to 6 preceding instructions for context (to catch a bare ori 0x8)
            Instruction prev = insn.getPrevious();
            java.util.List<String> ctx = new java.util.ArrayList<>();
            for (int i = 0; i < 6 && prev != null; i++) {
                ctx.add(0, "  prev[-" + (i + 1) + "] 0x" + prev.getAddress() + ": " + prev.toString());
                prev = prev.getPrevious();
            }
            for (String line : ctx) {
                println(line);
            }
            if (++count > 400) {
                println("... truncated at 400 matches");
                break;
            }
        }
        println("=== TOTAL MATCHES: " + count + " ===");
    }
}
