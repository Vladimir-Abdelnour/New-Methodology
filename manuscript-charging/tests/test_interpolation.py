from evload.interpolation import clip_and_interpolate_weights, weight_column_name


def test_dvmt_clip_and_adjacent_bins_sum_to_one():
    w = clip_and_interpolate_weights(21.0, [25, 35, 45])
    assert w[25] == 1.0
    assert abs(sum(w.values()) - 1.0) < 1e-12
    w = clip_and_interpolate_weights(30.0, [25, 35, 45])
    assert abs(w[25] - 0.5) < 1e-12
    assert abs(w[35] - 0.5) < 1e-12
    assert abs(sum(w.values()) - 1.0) < 1e-12
    w = clip_and_interpolate_weights(50.0, [25, 35, 45])
    assert w[45] == 1.0


def test_temp_clip_and_no_nearest_bin_rounding():
    w = clip_and_interpolate_weights(18.0, [-20, -10, 0, 10, 20, 30, 40])
    assert abs(w[10] - 0.2) < 1e-12
    assert abs(w[20] - 0.8) < 1e-12
    assert abs(sum(w.values()) - 1.0) < 1e-12
    assert weight_column_name(-20) == "w_m20"
    assert weight_column_name(10) == "w_10"
