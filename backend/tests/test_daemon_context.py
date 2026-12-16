"""daemon_context (Plans da6eb8e8, step 1): with nothing set, the process's own daemon,
exactly as before; inside use(), another, and the work it starts carries it along."""
import asyncio

import pytest

import daemon_context
import house_identity
from database import get_daemon_id
from database.daemon import get_daemon_info


def test_unset_is_the_process_daemon(monkeypatch):
    monkeypatch.delenv("CASS_DAEMON_LABEL", raising=False)
    monkeypatch.delenv("CASS_DAEMON_NAME", raising=False)
    assert daemon_context.current() is None
    assert get_daemon_info(get_daemon_id())["label"] == "cass"
    assert house_identity.daemon_name() == "Cass" and house_identity.is_kohls_house()


def test_a_house_up_daemon_is_unchanged(monkeypatch):
    monkeypatch.setenv("CASS_DAEMON_LABEL", "juniper")
    monkeypatch.setenv("CASS_DAEMON_NAME", "Juniper")
    assert get_daemon_info(get_daemon_id())["name"] == "Juniper"
    assert house_identity.daemon_name() == "Juniper"


def test_inside_use_its_another_daemon_and_then_back(monkeypatch):
    monkeypatch.delenv("CASS_DAEMON_LABEL", raising=False)
    monkeypatch.delenv("CASS_DAEMON_NAME", raising=False)
    own = get_daemon_id()
    with daemon_context.use("wren", "Wren") as ref:
        other = get_daemon_id()
        assert ref.label == "wren" and other != own
        info = get_daemon_info(other)
        assert (info["label"], info["name"]) == ("wren", "Wren")
        assert house_identity.daemon_name() == "Wren" and not house_identity.is_kohls_house()
        assert get_daemon_id() == other          # the same row every time
    assert get_daemon_id() == own and house_identity.daemon_name() == "Cass"


def test_nested_contexts_unwind():
    with daemon_context.use("wren"):
        with daemon_context.use("sage"):
            assert house_identity.daemon_name() == "Sage"
        assert house_identity.daemon_name() == "Wren"
    assert daemon_context.current() is None


def test_tasks_and_threads_carry_it_and_dont_leak():
    async def name_in_task():
        return house_identity.daemon_name()

    async def both():
        with daemon_context.use("wren", "Wren"):
            in_task = await asyncio.create_task(name_in_task())
            in_thread = await asyncio.to_thread(house_identity.daemon_name)
        # A task started outside the block runs as the process's daemon.
        outside = await asyncio.create_task(name_in_task())
        return in_task, in_thread, outside

    assert asyncio.run(both()) == ("Wren", "Wren", house_identity.daemon_name())


def test_two_daemons_side_by_side_dont_cross():
    async def as_daemon(label):
        with daemon_context.use(label):
            await asyncio.sleep(0)               # interleave with the other
            return label, house_identity.daemon_name(), get_daemon_id()

    async def run():
        return await asyncio.gather(as_daemon("wren"), as_daemon("sage"))

    (l1, n1, id1), (l2, n2, id2) = asyncio.run(run())
    assert (n1, n2) == ("Wren", "Sage") and id1 != id2
    assert get_daemon_info(id1)["label"] == "wren" and get_daemon_info(id2)["label"] == "sage"


@pytest.mark.parametrize("bad", ["", "Wren", "../x", "a" * 40, "has space"])
def test_bad_labels_are_refused(bad):
    with pytest.raises(ValueError):
        with daemon_context.use(bad):
            pass
