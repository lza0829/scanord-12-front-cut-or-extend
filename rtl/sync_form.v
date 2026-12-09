`include "timing_params.vh"

// Sync former: active-low pulses from beam counts (polarity hook for topics).
module sync_form (
    input  wire [`X_W:0]        h_count,
    input  wire [`Y_W:0]        v_count,
    input  wire                 pol_h_low,
    input  wire                 pol_v_low,
    output wire                 hsync,
    output wire                 vsync
);
    wire h_raw_n = ~(h_count < `H_SYNC_W);
    wire v_raw_n = ~(v_count < `V_SYNC_W);
    assign hsync = pol_h_low ? h_raw_n : ~h_raw_n;
    assign vsync = pol_v_low ? v_raw_n : ~v_raw_n;
endmodule
