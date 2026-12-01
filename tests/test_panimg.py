import os
import shutil
import signal
from collections.abc import Iterator
from pathlib import Path

import pytest

from panimg import convert
from panimg.image_builders import image_builder_mhd
from panimg.models import SimpleITKImage
from tests import RESOURCE_PATH


class BuilderError(Exception):
    pass


def segfaulting_builder(*, files: set[Path]) -> Iterator[SimpleITKImage]:
    os.kill(os.getpid(), signal.SIGSEGV)
    yield from ()


def raising_builder(*, files: set[Path]) -> Iterator[SimpleITKImage]:
    raise BuilderError("Unexpected error")
    yield from ()


@pytest.fixture
def input_directory(tmp_path: Path) -> Path:
    directory = tmp_path / "input"
    directory.mkdir()
    shutil.copy(
        RESOURCE_PATH / "image10x10x10.mha", directory / "image10x10x10.mha"
    )
    return directory


def test_crashing_builder_is_reported_as_file_error(
    tmp_path: Path, input_directory: Path
):
    result = convert(
        input_directory=input_directory,
        output_directory=tmp_path / "output",
        builders=[segfaulting_builder],
        post_processors=[],
    )

    input_file = input_directory / "image10x10x10.mha"

    assert result.new_images == set()
    assert result.consumed_files == set()
    assert result.file_errors == {
        input_file: [
            "segfaulting_builder: image builder crashed "
            f"(exit code {-signal.SIGSEGV})"
        ]
    }


def test_files_are_passed_to_next_builder_after_crash(
    tmp_path: Path, input_directory: Path
):
    result = convert(
        input_directory=input_directory,
        output_directory=tmp_path / "output",
        builders=[segfaulting_builder, image_builder_mhd],
        post_processors=[],
    )

    assert len(result.new_images) == 1
    assert result.consumed_files == {input_directory / "image10x10x10.mha"}


def test_unexpected_builder_exception_is_raised(
    tmp_path: Path, input_directory: Path
):
    with pytest.raises(BuilderError, match="Unexpected error"):
        convert(
            input_directory=input_directory,
            output_directory=tmp_path / "output",
            builders=[raising_builder],
            post_processors=[],
        )


def test_unexpected_builder_exception_includes_child_traceback(
    tmp_path: Path, input_directory: Path
):
    with pytest.raises(BuilderError) as exception_info:
        convert(
            input_directory=input_directory,
            output_directory=tmp_path / "output",
            builders=[raising_builder],
            post_processors=[],
        )

    child_traceback = str(exception_info.value.__cause__)

    assert "in raising_builder" in child_traceback
    assert 'raise BuilderError("Unexpected error")' in child_traceback
