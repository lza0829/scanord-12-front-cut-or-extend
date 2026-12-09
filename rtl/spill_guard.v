`include "timing_params.vh"

// Empty hook: sync-over-window spill policy. Default is wire-through.
// Forks (forbid whole frame vs clip active) are left for policies to drive.
module spill_guard (
    input  wire            de_in,
    input  wire            sync_overlap,
    input  wire            mode_forbid,
    output wire            de_out,
    output wire            frame_kill
);
    // Passthrough stubs — model must implement real fork semantics.
    assign de_out = de_in;
    assign frame_kill = 1'b0;
    wire unused = sync_overlap ^ mode_forbid;
endmodule
