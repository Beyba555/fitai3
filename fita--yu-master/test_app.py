import os
import runpy
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import httpx
from fastapi.testclient import TestClient

from app import CATALOG, EXERCISE_DISPLAY, api_request, app, localize_exercise, make_program, templates


class TrainingPlanTests(unittest.TestCase):
    def setUp(self):
        self.profile = {
            "age": 30,
            "sessions_per_week": 3,
            "experience": "beginner",
            "equipment": ["bodyweight", "dumbbells"],
            "injuries": [],
        }

    def test_goal_changes_exercises_and_load(self):
        plans = {
            goal: make_program({**self.profile, "goal": goal})
            for goal in ("general_fitness", "strength", "mobility")
        }
        self.assertEqual(len({tuple(e["name"] for e in p["sessions"][0]["exercises"]) for p in plans.values()}), 3)
        self.assertEqual(plans["strength"]["sessions"][0]["exercises"][0]["sets"], 2)
        self.assertEqual(plans["mobility"]["sessions"][0]["exercises"][0]["rest"], 45)
        strength_names = {exercise["name"] for session in plans["strength"]["sessions"] for exercise in session["exercises"]}
        self.assertIn("Приседания с гантелью у груди", strength_names)
        self.assertTrue(all(exercise.get("description") for session in plans["strength"]["sessions"] for exercise in session["exercises"] if exercise["name"] == "Приседания с гантелью у груди"))

    def test_gym_profile_uses_only_gym_exercises(self):
        plan = make_program({**self.profile, "goal": "general_fitness", "equipment": ["gym"]})
        self.assertTrue(all(e["equipment"] == "gym" for s in plan["sessions"] for e in s["exercises"]))

    def test_every_catalog_exercise_has_a_technique_description(self):
        exercises = [exercise for goal in CATALOG.values() for group in goal.values() for exercise in group]
        self.assertTrue(exercises)
        for exercise in exercises:
            with self.subTest(exercise=exercise["name"]):
                self.assertTrue(localize_exercise(exercise).get("description"))

    def test_session_count_respects_age_limit(self):
        plan = make_program({**self.profile, "age": 16, "sessions_per_week": 4, "goal": "strength"})
        self.assertEqual(len(plan["sessions"]), 3)

    def test_exercise_localization_preserves_ids_and_adds_technique(self):
        english_names = (
            "Goblet Squat", "Dead Bug", "Bird Dog", "Hip Hinge", "Pallof Press",
            "Ankle Rocks", "90/90 Hip Switch", "Cat-Cow", "Wall Slides",
            "Wall Push-up Plus", "Knee-to-Wall", "Cossack Squat", "Band Pull Apart", "Hip Airplane",
        )
        for english_name in english_names:
            exercise = localize_exercise({"id": "keep-this-id", "name": english_name})
            self.assertEqual(exercise["id"], "keep-this-id")
            self.assertNotIn(english_name, exercise["name"])
            self.assertTrue(exercise["description"])
        for goal in CATALOG.values():
            for exercise_group in goal.values():
                for exercise in exercise_group:
                    self.assertFalse(any(char.isascii() and char.isalpha() for char in exercise["name"]))


class WebPageTests(unittest.TestCase):
    @patch.dict(os.environ, {"VERCEL": "1", "VERCEL_GIT_COMMIT_SHA": "abc123"})
    def test_vercel_starts_without_public_directory(self):
        root = Path(__file__).resolve().parent
        with tempfile.TemporaryDirectory() as folder:
            bundle = Path(folder)
            shutil.copy(root / "app.py", bundle)
            shutil.copytree(root / "templates", bundle / "templates")
            server = runpy.run_path(str(bundle / "app.py"))["app"]
            with TestClient(server) as client:
                self.assertEqual(client.get("/health").status_code, 200)
                login = client.get("/")
                self.assertEqual(login.status_code, 200)
                self.assertIn('href="/styles.css?v=abc123"', login.text)
                self.assertEqual(client.get("/reset-password").status_code, 200)

    def test_login_and_reset_pages_render(self):
        client = TestClient(app)
        login = client.get("/")
        self.assertEqual(login.status_code, 200)
        self.assertIn("Войти", login.text)
        self.assertRegex(login.text, r'href="/styles\.css\?v=\d+"')
        self.assertEqual(client.get("/reset-password").status_code, 200)
        self.assertIn("Новый пароль", client.get("/reset-password").text)
        css = client.get("/styles.css")
        self.assertEqual(css.status_code, 200)
        self.assertIn("@media (max-width: 620px)", css.text)
        for image in ("fitai-strength.webp", "fitai-training.webp", "fitai-mobility.webp", "fitai-progress.webp"):
            response = client.get(f"/images/{image}")
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.headers["content-type"], "image/webp")

    def test_workout_pages_require_login_and_templates_compile(self):
        client = TestClient(app, follow_redirects=False)
        self.assertEqual(client.get("/workouts").status_code, 303)
        self.assertEqual(client.get("/progress").status_code, 303)
        for name in ("dashboard.html", "workouts.html", "progress.html", "questionnaire.html"):
            templates.env.get_template(name)

    def test_supabase_connection_error_is_explained(self):
        with patch("app.configured", return_value=True), patch(
            "app.httpx.request", side_effect=httpx.ConnectError("socket denied")
        ):
            with self.assertRaisesRegex(RuntimeError, "Не удалось подключиться к Supabase"):
                api_request("/auth/v1/recover", method="POST", data={"email": "test@example.com"})

    def test_missing_program_rpc_is_explained(self):
        response = httpx.Response(
            404,
            json={"message": "Could not find the function public.save_python_program(p_profile, p_program) in the schema cache"},
        )
        with patch("app.configured", return_value=True), patch("app.httpx.request", return_value=response):
            with self.assertRaisesRegex(RuntimeError, "202612200004_workout_tracking.sql"):
                api_request("/rest/v1/rpc/save_python_program", method="POST", data={})

    def test_program_rls_error_points_to_repair_migration(self):
        response = httpx.Response(
            403,
            json={"message": 'new row violates row-level security policy for table "programs"'},
        )
        with patch("app.configured", return_value=True), patch("app.httpx.request", return_value=response):
            with self.assertRaisesRegex(RuntimeError, "202612220001_program_save_rls.sql"):
                api_request("/rest/v1/rpc/save_python_program", method="POST", data={})


if __name__ == "__main__":
    unittest.main()
