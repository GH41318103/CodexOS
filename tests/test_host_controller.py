import importlib.util
import unittest
from pathlib import Path


SCRIPT = Path(__file__).parents[1] / "scripts" / "host_controller.py"
SPEC = importlib.util.spec_from_file_location("host_controller", SCRIPT)
assert SPEC is not None and SPEC.loader is not None
HOST_CONTROLLER = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(HOST_CONTROLLER)


class HostControllerTests(unittest.TestCase):
    def test_checkpoint_name_validation(self) -> None:
        self.assertEqual(
            HOST_CONTROLLER.validate_checkpoint_name("codexos-1"),
            "codexos-1",
        )
        for invalid in ("", "bad name", "../escape", "a" * 65):
            with self.assertRaises(ValueError):
                HOST_CONTROLLER.validate_checkpoint_name(invalid)

    def test_qmp_error_is_a_runtime_error(self) -> None:
        self.assertTrue(
            issubclass(HOST_CONTROLLER.QMPError, RuntimeError)
        )

    def test_run_arguments_are_parsed(self) -> None:
        parsed = HOST_CONTROLLER.parse_arguments(
            [
                "run",
                "--kernel",
                "bzImage",
                "--rootfs",
                "rootfs.ext2",
                "--workspace",
                "workspace",
                "--kvm",
            ]
        )
        self.assertEqual(parsed.action, "run")
        self.assertEqual(str(parsed.kernel), "bzImage")
        self.assertEqual(str(parsed.rootfs), "rootfs.ext2")
        self.assertEqual(str(parsed.workspace), "workspace")
        self.assertTrue(parsed.kvm)


if __name__ == "__main__":
    unittest.main()
