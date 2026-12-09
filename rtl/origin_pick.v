`include "timing_params.vh"

// Empty hook: coordinate origin authority (window start vs sync-end).
module origin_pick (
    input  wire [`X_W-1:0] pix_x_raw,
    input  wire [`Y_W-1:0] pix_y_raw,
    input  wire            in_active,
    input  wire            mode_window,
    output wire [`X_W-1:0] pix_x,
    output wire [`Y_W-1:0] pix_y
);
    // Passthrough stubs — origin fork left open.
    assign pix_x = pix_x_raw;
    assign pix_y = pix_y_raw;
    wire unused = in_active ^ mode_window;
endmodule
