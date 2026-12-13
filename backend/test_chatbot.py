import unittest
from unittest.mock import patch

import httpx

from backend.app import app
from backend import auth
from backend.services.chatbot_service import respond_to_message


class DisasterChatbotTests(unittest.TestCase):
    def test_all_six_hazards_return_structured_safety_guidance(self):
        examples = {
            "cyclone": "How can I prepare for a cyclone?",
            "earthquake": "What is Drop Cover and Hold On?",
            "flood": "What should I do during a flood?",
            "wildfire": "How do I stay safe during a wildfire?",
            "landslide": "There is heavy rainfall and I see cracks near my house.",
            "tsunami": "What should I do during a tsunami?",
        }

        for disaster, message in examples.items():
            with self.subTest(disaster=disaster):
                reply = respond_to_message(message)
                self.assertIn(f"Disaster: {disaster.title()}", reply)
                self.assertIn("Immediate safety actions", reply)
                self.assertIn("Before the disaster", reply)
                self.assertIn("During the disaster", reply)
                self.assertIn("After the disaster", reply)
                self.assertIn("Emergency kit", reply)
                self.assertIn("Important warnings", reply)
                self.assertIn("not a verified live alert", reply)

    def test_general_kit_question_returns_preparedness_checklist(self):
        reply = respond_to_message("Emergency Kit Checklist")

        self.assertIn("Emergency kit checklist", reply)
        self.assertIn("Water", reply)
        self.assertIn("medicines", reply)

    def test_critical_hazard_instructions_are_explicit(self):
        earthquake = respond_to_message("What does Drop, Cover and Hold On mean?")
        flood = respond_to_message("What should I do during a flood?")
        tsunami = respond_to_message("What should I do during a tsunami?")

        self.assertIn("DROP to your hands and knees", earthquake)
        self.assertIn("Never walk, swim, or drive through floodwater", flood)
        self.assertIn("move inland or to high ground immediately", tsunami)
        self.assertIn("Never go to the beach to watch tsunami waves", tsunami)
        self.assertIn("until officials give an all-clear", tsunami)

    def test_unknown_question_does_not_invent_live_conditions(self):
        reply = respond_to_message("Is my neighborhood safe right now?")

        self.assertIn("I cannot verify live conditions", reply)
        self.assertIn("not a verified live alert", reply)

    def test_generic_life_threatening_message_prioritizes_emergency_help(self):
        reply = respond_to_message("I am trapped and injured")

        self.assertIn("contact local emergency services", reply)
        self.assertIn("call 112", reply)

    def test_empty_message_prompts_for_a_question(self):
        self.assertIn("Please enter", respond_to_message("   "))


class DisasterChatbotApiTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.client = httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app),
            base_url="http://test",
        )

    async def asyncTearDown(self):
        await self.client.aclose()

    async def test_chat_endpoint_returns_landslide_guidance(self):
        with patch.object(auth, "current_user", return_value="test-user"):
            response = await self.client.post(
                "/api/chat",
                json={"message": "Heavy rain and cracks appeared near my house"},
            )

        self.assertEqual(response.status_code, 200)
        self.assertIn("Disaster: Landslide", response.json()["reply"])

    async def test_chat_endpoint_rejects_oversized_messages(self):
        with patch.object(auth, "current_user", return_value="test-user"):
            response = await self.client.post("/api/chat", json={"message": "x" * 2001})

        self.assertEqual(response.status_code, 422)


if __name__ == "__main__":
    unittest.main()
