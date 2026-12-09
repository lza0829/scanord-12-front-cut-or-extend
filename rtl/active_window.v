`include "timing_params.vh"

// Active pixel window + zero-based coordinates inside the window.
module active_window (
    input  wire [`X_W:0]        h_count,
    input  wire [`Y_W:0]        v_count,
    output wire                 de,
    output wire [`X_W-1:0]      pix_x,
    output wire [`Y_W-1:0]      pix_y
);
    wire h_active;
    wire v_active;
    localparam integer H0 = `H_SYNC_W + `H_BACK_W;
    localparam integer V0 = `V_SYNC_W + `V_BACK_W;

    assign h_active = (h_count >= H0) && (h_count < (H0 + `H_ACTIVE_W));
    assign v_active = (v_count >= V0) && (v_count < (V0 + `V_ACTIVE_W));
    assign de = h_active & v_active;

    assign pix_x = de ? (h_count - H0) : {`X_W{1'b0}};
    assign pix_y = de ? (v_count - V0) : {`Y_W{1'b0}};
endmodule
