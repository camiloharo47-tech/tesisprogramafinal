import unittest
from unittest.mock import Mock, patch
from app.services.ollama_service import OllamaService


class OllamaOptionsTests(unittest.TestCase):
    @patch('app.services.ollama_service.requests.post')
    def test_thinking_is_disabled_only_when_explicit(self, post):
        response = Mock()
        response.json.return_value = {'response': '{"text":"Texto"}', 'done_reason': 'stop'}
        post.return_value = response
        OllamaService().generate_json('prompt', {})
        self.assertNotIn('think', post.call_args.kwargs['json'])
        OllamaService(model_name='qwen3:8b', thinking=False).generate_json('prompt', {})
        self.assertIs(post.call_args.kwargs['json']['think'], False)
        self.assertEqual(post.call_args.kwargs['json']['model'], 'qwen3:8b')

    @patch('app.services.ollama_service.requests.post')
    def test_truncated_response_is_not_accepted(self, post):
        response = Mock()
        response.json.return_value = {'response': '{"text":"Texto incompleto"}', 'done_reason': 'length'}
        post.return_value = response
        with self.assertRaises(ValueError):
            OllamaService().generate_json('prompt', {})
