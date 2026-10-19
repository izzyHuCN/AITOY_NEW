import unittest
from tools.test_rabbit import load_router


class DesktopEntryTests(unittest.TestCase):
    def test_four_user_acceptance_questions(self):
        router = load_router()
        for question, route, answer in (
            ('你是谁', 'A_LOCAL', 'identity'),
            ('你的耳朵会发光吗', 'A_LOCAL', 'ears'),
            ('为什么天空是蓝色的', 'A_FALLBACK', None),
            ('我不想知道你是谁', 'A_FALLBACK', None),
        ):
            with self.subTest(question=question):
                result = router.ask(question, question)
                self.assertEqual(result.route, route)
                if answer:
                    self.assertEqual(result.answer_id, answer)
                self.assertTrue(router.bundle.audio(result.audio_id).startswith(b'OggS'))
