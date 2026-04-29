import networkx as nx

class KnowledgeGraph:
    def __init__(self):
        self.graph = nx.DiGraph()

    def add_entity(self, name, etype):
        self.graph.add_node(name, type=etype)

    def add_relationship(self, subj, obj, relation):
        self.graph.add_edge(subj, obj, label=relation)

    def upsert_document_entities(self, filename, entities):
        """Link a document to its extracted entities."""
        self.graph.add_node(filename, type='DOCUMENT')
        for entity in entities:
            ent_name = entity.get('name')
            ent_type = entity.get('type', 'Unknown')
            if ent_name:
                self.add_entity(ent_name, ent_type)
                self.add_relationship(filename, ent_name, 'CONTAINS')

    def delete_document(self, filename):
        """Remove a document and its outgoing 'CONTAINS' edges."""
        if filename in self.graph:
            self.graph.remove_node(filename)

    def query_related(self, entity):
        if entity in self.graph:
            return list(self.graph.neighbors(entity))
        return []