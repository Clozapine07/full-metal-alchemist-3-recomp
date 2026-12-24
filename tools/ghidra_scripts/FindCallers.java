// Diagnostic only: lists the functions that reference each address given as a
// -postScript argument (hex), with the referencing instruction and, on request,
// the decompiled caller body. Read-only with respect to the program.
// @category PS2Recomp
import ghidra.app.script.GhidraScript;
import ghidra.app.decompiler.DecompInterface;
import ghidra.app.decompiler.DecompileResults;
import ghidra.program.model.address.Address;
import ghidra.program.model.listing.Function;
import ghidra.program.model.symbol.Reference;
import ghidra.program.model.symbol.ReferenceIterator;

public class FindCallers extends GhidraScript {
    @Override
    public void run() throws Exception {
        String[] args = getScriptArgs();
        boolean withBody = args.length > 0 && args[0].equalsIgnoreCase("--body");
        DecompInterface decomp = new DecompInterface();
        decomp.toggleCCode(true);
        decomp.openProgram(currentProgram);

        for (String raw : args) {
            if (raw.startsWith("--")) {
                continue;
            }
            long value = Long.decode(raw);
            Address addr = toAddr(value);
            println("=== XREFS TO " + raw + " ===");
            ReferenceIterator it = currentProgram.getReferenceManager().getReferencesTo(addr);
            int count = 0;
            for (Reference ref : it) {
                Address from = ref.getFromAddress();
                Function caller = getFunctionContaining(from);
                println("  from=0x" + Long.toHexString(from.getOffset())
                    + " caller=" + (caller == null ? "<none>" : caller.getName())
                    + (caller == null ? "" : " entry=0x" + Long.toHexString(caller.getEntryPoint().getOffset()))
                    + " type=" + ref.getReferenceType());
                if (withBody && caller != null) {
                    DecompileResults res = decomp.decompileFunction(caller, 120, monitor);
                    if (res.decompileCompleted() && res.getDecompiledFunction() != null) {
                        println(res.getDecompiledFunction().getC());
                    } else {
                        println("DECOMPILE_FAILED: " + res.getErrorMessage());
                    }
                }
                if (++count > 64) {
                    println("  ... truncated");
                    break;
                }
            }
            if (count == 0) {
                println("  none");
            }
        }
        decomp.dispose();
    }
}
