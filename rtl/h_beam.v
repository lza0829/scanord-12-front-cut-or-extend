`include "timing_params.vh"

// Horizontal beam: advances every clock; emits line-end strobe.
module h_beam (
    input  wire                 clk,
    input  wire                 rst_n,
    output reg  [`X_W:0]        h_count,
    output wire                 h_wrap,
    output wire                 hsync_n
);
    assign h_wrap = (h_count == (`H_TOTAL - 1));

    // Active-low sync pulse over first H_SYNC_W clocks of the line.
    assign hsync_n = ~(h_count < `H_SYNC_W);

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n)
            h_count <= {(`X_W+1){1'b0}};
        else if (h_wrap)
            h_count <= {(`X_W+1){1'b0}};
        else
            h_count <= h_count + 1'b1;
    end
endmodule
