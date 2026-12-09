// Compact scan timing (sim-friendly; not a display driver product).
`ifndef SCANORD_TIMING_PARAMS_VH
`define SCANORD_TIMING_PARAMS_VH

`define H_SYNC_W   4
`define H_BACK_W   3
`define H_ACTIVE_W 16
`define H_FRONT_W  2
`define H_TOTAL    (`H_SYNC_W + `H_BACK_W + `H_ACTIVE_W + `H_FRONT_W)

`define V_SYNC_W   2
`define V_BACK_W   2
`define V_ACTIVE_W 8
`define V_FRONT_W  1
`define V_TOTAL    (`V_SYNC_W + `V_BACK_W + `V_ACTIVE_W + `V_FRONT_W)

`define X_W 5
`define Y_W 4

`endif
