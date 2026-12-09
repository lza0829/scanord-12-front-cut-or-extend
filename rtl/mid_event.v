`include "timing_params.vh"

// Mid-frame event: arm a one-shot clear request inside the frame body.
module mid_event (
    input  wire                 clk,
    input  wire                 rst_n,
    input  wire                 arm,
    input  wire [`Y_W:0]        fire_line,
    input  wire [`Y_W:0]        v_count,
    input  wire                 h_wrap,
    output reg                  fire_pulse
);
    reg armed;
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            armed <= 1'b0;
            fire_pulse <= 1'b0;
        end else begin
            fire_pulse <= 1'b0;
            if (arm)
                armed <= 1'b1;
            else if (armed && h_wrap && (v_count == fire_line)) begin
                fire_pulse <= 1'b1;
                armed <= 1'b0;
            end
        end
    end
endmodule
