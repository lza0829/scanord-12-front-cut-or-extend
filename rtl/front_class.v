`include "timing_params.vh"

// Empty hook: front-porch classification (cut vs still-active).
module front_class (
    input  wire            de_raw,
    input  wire            in_front,
    input  wire            mode_cut,
    output wire            de_adj
);
    assign de_adj = de_raw;
    wire unused = in_front ^ mode_cut;
endmodule
