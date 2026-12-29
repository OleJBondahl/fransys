from fransys_el.placement_pins import mating_face


def test_a_box_pin_named_in_keeps_its_own_mating_port_and_a_contact_faces_mate():
    assert mating_face(["in", "in.mate"]) == {"in": "in.mate"}
    assert mating_face(["x.in", "x.mate"]) == {"x.in": "x.mate"}
