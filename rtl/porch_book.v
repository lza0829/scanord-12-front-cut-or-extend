`include "timing_params.vh"

// Porch book: exposes programmed shoulder widths for mid-run topic hooks.
module porch_book (
    input  wire                 clk,
    input  wire                 rst_n,
    input  wire                 load_en,
    input  wire [3:0]           h_back_i,
    input  wire [3:0]           h_front_i,
    input  wire [3:0]           v_back_i,
    input  wire [3:0]           v_front_i,
    output reg  [3:0]           h_back_o,
    output reg  [3:0]           h_front_o,
    output reg  [3:0]           v_back_o,
    output reg  [3:0]           v_front_o
);
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            h_back_o  <= 4'd3;
            h_front_o <= 4'd2;
            v_back_o  <= 4'd2;
            v_front_o <= 4'd1;
        end else if (load_en) begin
            h_back_o  <= h_back_i;
            h_front_o <= h_front_i;
            v_back_o  <= v_back_i;
            v_front_o <= v_front_i;
        end
    end
endmodule
