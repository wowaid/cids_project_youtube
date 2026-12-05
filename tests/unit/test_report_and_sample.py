from pipeline.benchmark import write_sample
from pipeline.report import table


def test_html_table_escapes_titles():
    assert "&lt;script&gt;" in table(["title"], [("<script>",)])


def test_sample_keeps_header_and_requested_share(tmp_path):
    source, target = tmp_path / "all.csv", tmp_path / "part.csv"
    source.write_text("id\n" + "".join(f"{i}\n" for i in range(8)))
    assert write_sample(source, target, 25, 8) == 2
    assert target.read_text() == "id\n0\n1\n"
