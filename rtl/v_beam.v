`include "timing_params.vh"

// Vertical beam: advances on horizontal wrap; emits frame-end strobe.
module v_beam (
    input  wire                 clk,
    input  wire                 rst_n,
    input  wire                 h_wrap,
    output reg  [`Y_W:0]        v_count,
    output wire                 v_wrap,
    output wire                 vsync_n
);
    assign v_wrap = h_wrap && (v_count == (`V_TOTAL - 1));

    assign vsync_n = ~(v_count < `V_SYNC_W);

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n)
            v_count <= {(`Y_W+1){1'b0}};
        else if (h_wrap) begin
            if (v_count == (`V_TOTAL - 1))
                v_count <= {(`Y_W+1){1'b0}};
            else
                v_count <= v_count + 1'b1;
        end
    end
endmodule
