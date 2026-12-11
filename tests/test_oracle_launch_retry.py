"""Relance de la création de la VM Oracle : tailles gratuites, tri des erreurs, choix d'image."""
import random
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from scripts.cloud import oracle_launch_retry as retry


class ShapeTests(unittest.TestCase):
    def test_preference_order_is_kept(self):
        self.assertEqual(retry.parse_shapes("2:12, 1:6"), [(2.0, 12.0), (1.0, 6.0)])

    def test_sizes_beyond_the_free_offer_are_refused(self):
        # Offre réduite en 2026 : 2 OCPU et 12 Go au plus pour tout le compte.
        for text in ("4:24", "3:12", "2:16", "0:6", "2:1", "deux:12", ""):
            with self.subTest(text=text), self.assertRaises(ValueError):
                retry.parse_shapes(text)

    def test_one_size_per_round_in_turn(self):
        shapes = retry.parse_shapes("2:12,1:6")
        self.assertEqual([retry.shape_for_round(shapes, n) for n in (1, 2, 3)], [(2.0, 12.0), (1.0, 6.0), (2.0, 12.0)])

    def test_default_sizes_stay_free(self):
        default = retry.build_parser().parse_args([]).shapes
        for ocpus, memory in retry.parse_shapes(default):
            self.assertLessEqual(ocpus, retry.FREE_OCPUS)
            self.assertLessEqual(memory, retry.FREE_MEMORY_GB)


class MicroTests(unittest.TestCase):
    def test_ampere_defaults_are_unchanged(self):
        args = retry.parse_args([])
        self.assertEqual((args.shape, args.name), (retry.SHAPE, "fluxivance"))
        self.assertEqual((args.state.name, args.log.name, args.lock.name),
                         ("oracle_vm.json", "oracle_launch.log", "oracle_launch.lock"))

    def test_micro_shares_nothing_with_the_ampere_loop(self):
        ampere, micro = retry.parse_args([]), retry.parse_args(["--micro"])
        self.assertEqual((micro.shape, micro.name), (retry.MICRO_SHAPE, "fluxivance-micro"))
        for field in ("name", "state", "log", "lock"):
            with self.subTest(field=field):
                self.assertNotEqual(getattr(micro, field), getattr(ampere, field))

    def test_size_is_set_only_on_a_flexible_shape(self):
        models = SimpleNamespace(LaunchInstanceDetails=dict, LaunchInstanceShapeConfigDetails=dict,
                                 InstanceSourceViaImageDetails=dict, CreateVnicDetails=dict)
        ctx = {"ad": "AD-1", "tenancy": "t", "image": SimpleNamespace(id="i"), "subnet": SimpleNamespace(id="s")}
        ampere = retry.launch_details(models, ctx, retry.parse_args([]), 2, 12, "ssh-ed25519 x")
        micro = retry.launch_details(models, ctx, retry.parse_args(["--micro"]), 1, 1, "ssh-ed25519 x")
        self.assertEqual(ampere["shape_config"], {"ocpus": 2, "memory_in_gbs": 12})
        self.assertIsNone(micro["shape_config"])
        self.assertEqual((micro["shape"], micro["display_name"]), (retry.MICRO_SHAPE, "fluxivance-micro"))
        self.assertEqual(micro["source_details"]["boot_volume_size_in_gbs"], 50)


class SingleInstanceTests(unittest.TestCase):
    def test_second_loop_is_refused_until_the_first_ends(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "boucle.lock"
            first = retry.single_instance(path)
            self.assertIsNotNone(first)
            self.assertIsNone(retry.single_instance(path))
            first.close()
            again = retry.single_instance(path)
            self.assertIsNotNone(again)
            again.close()


class ErrorTests(unittest.TestCase):
    def test_capacity_errors_are_retried(self):
        self.assertEqual(retry.classify_error(500, "InternalError", "Out of host capacity."), "capacity")
        self.assertEqual(
            retry.classify_error(500, "InternalError", "Out of capacity for shape VM.Standard.A1.Flex"), "capacity")

    def test_throttling_slows_down(self):
        self.assertEqual(retry.classify_error(429, "TooManyRequests", "Too many requests"), "throttled")

    def test_other_errors_stop_the_loop(self):
        for status, code, message in ((401, "NotAuthenticated", "bad key"), (400, "LimitExceeded", "limit"),
                                      (500, "InternalError", "unexpected")):
            with self.subTest(code=code):
                self.assertEqual(retry.classify_error(status, code, message), "fatal")

    def test_outside_creation_only_oracle_side_errors_are_retried(self):
        self.assertTrue(retry.is_transient(429))
        self.assertTrue(retry.is_transient(503))
        self.assertFalse(retry.is_transient(401))
        self.assertFalse(retry.is_transient(404))

    def test_throttled_delay_is_longer(self):
        rng = random.Random(0)
        normal = retry.next_delay(600, 0, rng=rng)
        slow = retry.next_delay(600, 0, throttled=True, rng=rng)
        self.assertEqual(normal, 600)
        self.assertEqual(slow, 1800)


class ImageTests(unittest.TestCase):
    def test_full_image_is_preferred_to_minimal(self):
        images = [SimpleNamespace(display_name="Canonical-Ubuntu-24.04-Minimal-aarch64-2026.11.05-0"),
                  SimpleNamespace(display_name="Canonical-Ubuntu-24.04-aarch64-2026.11.05-0")]
        self.assertEqual(retry.pick_image(images).display_name, "Canonical-Ubuntu-24.04-aarch64-2026.11.05-0")

    def test_no_full_image_gives_none(self):
        self.assertIsNone(retry.pick_image([SimpleNamespace(display_name="Canonical-Ubuntu-24.04-Minimal")]))


if __name__ == "__main__":
    unittest.main()
