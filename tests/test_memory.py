from core.memory import JarvisMemory


def test_remember_and_get_named_fact(tmp_path):
    with JarvisMemory(str(tmp_path / "mem.db")) as memory:
        memory.remember_fact("Silas", key="nome")
        assert memory.get_fact("nome") == "Silas"


def test_named_fact_is_replaced_not_duplicated(tmp_path):
    with JarvisMemory(str(tmp_path / "mem.db")) as memory:
        memory.remember_fact("Silas", key="nome")
        memory.remember_fact("Silas Souza", key="nome")
        assert memory.get_fact("nome") == "Silas Souza"
        assert len(memory.all_facts()) == 1


def test_free_facts_are_kept_and_deduplicated(tmp_path):
    with JarvisMemory(str(tmp_path / "mem.db")) as memory:
        memory.remember_fact("eu torço pro Fluminense")
        memory.remember_fact("eu torço pro Fluminense")
        memory.remember_fact("eu gosto de café")
        values = [fact["value"] for fact in memory.all_facts()]
        assert values == ["eu torço pro Fluminense", "eu gosto de café"]


def test_memory_persists_between_instances(tmp_path):
    db = str(tmp_path / "mem.db")
    with JarvisMemory(db) as memory:
        memory.remember_fact("Silas", key="nome")
    with JarvisMemory(db) as memory:
        assert memory.get_fact("nome") == "Silas"


def test_summary_and_forget(tmp_path):
    with JarvisMemory(str(tmp_path / "mem.db")) as memory:
        assert "Ainda não aprendi nada" in memory.summary_for_user()
        memory.remember_fact("Silas", key="nome")
        memory.remember_fact("eu gosto de café")
        summary = memory.summary_for_user()
        assert "seu nome é Silas" in summary
        assert "eu gosto de café" in summary
        assert memory.forget_fact("nome") is True
        assert memory.get_fact("nome") is None
        memory.forget_everything()
        assert memory.all_facts() == []


def test_interactions_are_logged_in_order(tmp_path):
    with JarvisMemory(str(tmp_path / "mem.db")) as memory:
        memory.log_interaction("status do sistema", "CPU em 10 por cento.")
        memory.log_interaction("qual é meu nome", "Seu nome é Silas.")
        recent = memory.recent_interactions()
        assert [item["command"] for item in recent] == [
            "status do sistema",
            "qual é meu nome",
        ]
