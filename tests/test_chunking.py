from first_principles_ai.chunking import chunk_document, recursive_split, split_sentences

def test_arabic_sentence_boundaries():
    assert split_sentences('هذا سؤال؟ هذا جواب. Next sentence!') == ['هذا سؤال؟','هذا جواب.','Next sentence!']

def test_heading_metadata():
    c=chunk_document('# مقدمة\nهذه جملة أولى. هذه جملة ثانية.\n\n## المنهج\nتفاصيل المنهج.',max_chars=80,min_chars=0,overlap_units=0)
    assert c[0].section_path == ('مقدمة',) and c[0].text.startswith('# مقدمة')
    assert any(x.section_path == ('مقدمة','المنهج') for x in c)

def test_code_fence_is_atomic():
    c=chunk_document('# Code\n```python\nx = 1\nprint(x)\n```',max_chars=10,min_chars=0)
    code=[x for x in c if x.kind=='code']
    assert len(code)==1 and 'print(x)' in code[0].text and code[0].text.endswith('```')

def test_table_and_list_are_preserved():
    c=chunk_document('# Data\n| A | B |\n|---|---|\n| 1 | 2 |\n\n- first\n- second',max_chars=8,min_chars=0)
    assert any(x.kind=='table' and '| 1 | 2 |' in x.text for x in c)
    assert any(x.kind=='list' and '- second' in x.text for x in c)

def test_oversized_atomic_block_is_preserved():
    c=chunk_document('```\n'+'x'*100+'\n```',max_chars=20,min_chars=0)
    assert len(c)==1 and len(c[0].text)>20

def test_empty_and_invalid_budget():
    assert chunk_document('') == []
    try: chunk_document('x',max_chars=0)
    except ValueError: return
    raise AssertionError('expected ValueError')

def test_recursive_baseline():
    assert all(len(x)<=8 for x in recursive_split('alpha beta gamma delta',max_chars=8))
