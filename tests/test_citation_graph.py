import unittest
from engine.citation_graph import build_citation_graph


class CitationGraphTests(unittest.TestCase):
    def test_builds_only_explicit_internal_citation_and_related_edges(self):
        papers=[
          {"id":"W1","title":"A","field":"Energy","referenced_works":["W2","W999"],"related_works":["W3"]},
          {"id":"W2","title":"B","field":"Computer Science","referenced_works":[],"related_works":[]},
          {"id":"W3","title":"C","field":"Engineering","referenced_works":[],"related_works":[]}]
        graph=build_citation_graph(papers)
        self.assertEqual(graph["stats"]["retrieved_paper_nodes"],3)
        self.assertEqual(graph["stats"]["internal_citation_edges"],1)
        self.assertEqual(graph["stats"]["internal_related_work_edges"],1)
        self.assertEqual({e["relation"] for e in graph["edges"]},{"cites","related_work"})
        self.assertNotIn("W999",{n["id"] for n in graph["nodes"]})

    def test_reports_shared_reference_support_and_expansion_provenance(self):
        papers=[
          {"id":"W1","title":"A","referenced_works":["R1","R2","R3"]},
          {"id":"W2","title":"B","referenced_works":["R1","R2","R4"]},
          {"id":"W3","title":"C","source":"OpenAlex citation expansion",
           "citation_parent_papers":[{"title":"A","url":"https://example.org/a"}]}]
        graph=build_citation_graph(papers)
        self.assertEqual(graph["stats"]["citation_expansion_papers"],1)
        self.assertEqual(graph["stats"]["citation_parent_links"],1)
        self.assertEqual(graph["shared_reference_pairs"][0]["shared_reference_count"],2)

    def test_edge_count_is_bounded(self):
        papers=[{"id":"W1","referenced_works":["W2","W3","W4"]},
          {"id":"W2"},{"id":"W3"},{"id":"W4"}]
        graph=build_citation_graph(papers,max_edges=1)
        self.assertEqual(len(graph["edges"]),1)


if __name__=="__main__":
    unittest.main()
