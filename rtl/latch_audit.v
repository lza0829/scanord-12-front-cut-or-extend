`include "timing_params.vh"

// Empty hook: synth-side latch risk flag for veto-vs-waveonly fork.
module latch_audit (
    input  wire clk,
    input  wire rst_n,
    input  wire suspect,
    output reg  risk_latched
);
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n)
            risk_latched <= 1'b0;
        else
            risk_latched <= suspect; // intentional passthrough; policies decide gating
    end
endmodule
