from tools.compare_speech_beams import edit_distance, tokens


def test_word_error_measure_keeps_negation_and_counts_insert_delete_substitute():
    assert tokens('Tôi KHÔNG đồng ý!') == ['toi', 'khong', 'dong', 'y']
    assert edit_distance(tokens('không đồng ý'), tokens('đồng ý')) == 1
    assert edit_distance([], ['a', 'b']) == 2
    assert edit_distance(['a', 'b'], ['a', 'c']) == 1
