// Diagnostic only: prints the Ghidra decompiler's C output for the function
// containing each address given in -postScript arguments (hex, e.g. 0x10be98).
// Uses the R5900 language already loaded in the project; no mutation.
// @category PS2Recomp
import ghidra.app.script.GhidraScript;
import ghidra.app.decompiler.DecompInterface;
import ghidra.app.decompiler.DecompileResults;
import ghidra.program.model.address.Address;
import ghidra.program.model.listing.Function;

public class DecompileAt extends GhidraScript {
    @Override
    public void run() throws Exception {
        String[] args = getScriptArgs();
        DecompInterface decomp = new DecompInterface();
        decomp.toggleCCode(true);
        decomp.toggleSyntaxTree(true);
        decomp.openProgram(currentProgram);

        for (String raw : args) {
            long value = Long.decode(raw);
            Address addr = toAddr(value);
            Function fn = getFunctionContaining(addr);
            if (fn == null) {
                println("NO_FUNCTION_AT " + raw);
                continue;
            }
            println("=== FUNCTION " + fn.getName() + " entry=0x"
                + Long.toHexString(fn.getEntryPoint().getOffset()) + " (asked " + raw + ") ===");
            DecompileResults res = decomp.decompileFunction(fn, 120, monitor);
            if (!res.decompileCompleted() || res.getDecompiledFunction() == null) {
                println("DECOMPILE_FAILED: " + res.getErrorMessage());
            } else {
                println(res.getDecompiledFunction().getC());
            }
        }
        decomp.dispose();
    }
}
