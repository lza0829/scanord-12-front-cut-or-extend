`include "timing_params.vh"

// Frame stamp counter: increments on frame_end.
module frame_stamp (
    input  wire                 clk,
    input  wire                 rst_n,
    input  wire                 frame_end,
    output reg  [7:0]           frame_id
);
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n)
            frame_id <= 8'd0;
        else if (frame_end)
            frame_id <= frame_id + 8'd1;
    end
endmodule
