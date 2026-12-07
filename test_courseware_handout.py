import json
from pathlib import Path
import tempfile
import unittest
from courseware_handout import align, parse_vtt, lesson_model, html_document, docx_bytes

class HandoutTests(unittest.TestCase):
    def test_revisit_and_zero_are_not_deduplicated(self):
        events=[{'time':0,'file':'a.jpg'},{'time':10,'file':'b.jpg'},{'time':20,'file':'a.jpg'}]
        cues=[{'start':1,'end':3,'text':'first'},{'start':11,'end':12,'text':'second'},{'start':21,'end':22,'text':'revisit'}]
        sections=align(events,cues)
        self.assertEqual([s['file'] for s in sections],['a.jpg','b.jpg','a.jpg'])
        self.assertEqual([s['cues'][0]['text'] for s in sections],['first','second','revisit'])
    def test_crossing_cue_assigned_once_to_longest_overlap(self):
        sections=align([{'time':0,'file':'a'},{'time':10,'file':'b'}],[{'start':9,'end':15,'text':'whole sentence'}])
        self.assertEqual([len(s['cues']) for s in sections],[0,1])
        self.assertEqual(sections[1]['cues'][0]['text'],'whole sentence')
    def test_identical_time_matches_last_player_event(self):
        sections=align([{'time':0,'file':'a'},{'time':0,'file':'b'}],[{'start':0,'end':3,'text':'x'}])
        self.assertEqual([len(s['cues']) for s in sections],[0,1])
    def test_speech_before_first_screen_preserved(self):
        sections=align([{'time':20,'file':'a'}],[{'start':0,'end':4,'text':'opening'}])
        self.assertEqual(sections[0]['cues'][0]['text'],'opening')
    def test_missing_courseware_keeps_speech(self):
        cues=[{'start':0,'end':1,'text':'x'}]
        self.assertEqual(align([],cues)[0]['cues'],cues)
    def test_vtt_preserves_fraction_and_multiline(self):
        rows=parse_vtt('WEBVTT\n\n1\n00:00:01.250 --> 00:00:03.500 align:start\nA &amp; B\nsecond line\n')
        self.assertEqual(rows,[{'start':1.25,'end':3.5,'text':'A & B\nsecond line'}])
    def test_negative_duration_rejected(self):
        with self.assertRaises(ValueError):parse_vtt('00:00:03.000 --> 00:00:01.000\nx')
    def test_pending_model_and_path_boundary(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);assets=root/'lesson.assets';assets.mkdir()
            (assets/'timeline.json').write_text(json.dumps([{'time':0,'file':'a.jpg'}]))
            self.assertEqual(lesson_model(root,'lesson')['status'],'waiting_subtitles')
            (assets/'timeline.json').write_text(json.dumps([{'time':0,'file':'../outside.jpg'}]))
            with self.assertRaises(ValueError):lesson_model(root,'lesson')
    def test_html_escapes_original_transcript(self):
        model={'course':'<script>','lesson':'L','date':'','status':'ready','sections':[{'file':None,'start':0,'end':2,'cues':[{'start':0,'end':2,'text':'<img src=x onerror=alert(1)>'}]}]}
        html=html_document(model,'/')
        self.assertNotIn('<img src=x',html)
        self.assertIn('&lt;img src=x',html)
        self.assertIn('data-time="0"',html)
    def test_docx_contains_original_text(self):
        from zipfile import ZipFile
        from io import BytesIO
        model={'course':'Course','lesson':'L','sections':[{'file':None,'start':0,'end':2,'cues':[{'start':1.25,'end':2,'text':'Original explanation & chemistry'}]}]}
        content=docx_bytes(model,Path('/unused'))
        with ZipFile(BytesIO(content)) as z:
            xml=z.read('word/document.xml').decode()
        self.assertIn('Original explanation &amp; chemistry',xml)
        self.assertIn('00:00:01',xml)

if __name__=='__main__':unittest.main()
