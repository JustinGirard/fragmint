import uuid

from clients.python.client_data import InvokeSpec
from nodejobs.dependencies.BaseData import BaseData
from nodejobs.dependencies.BaseSession import DataSession


class AccountCredentials(BaseData):
    email: str
    token: str


class HttpInvokeRequest(BaseData):
    host: str
    account: AccountCredentials
    invocation: InvokeSpec


class NodeDefinition(BaseData):
    type: str
    name: str
    fields: dict

    def do_pre_process(self, in_dict):
        data = BaseData(in_dict)
        if type(self).name not in data:
            data[type(self).name] = f"nd_{uuid.uuid4().hex[:8]}"
        return data


class CreateNodeRequest(BaseData):
    host: (str, None)
    data_session: (DataSession, None)
    account: AccountCredentials
    node: NodeDefinition


class CreateGraphRequest(BaseData):
    host: (str, None)
    data_session: (DataSession, None)
    account: AccountCredentials
    name: str


class GraphOperationRequest(BaseData):
    host: (str, None)
    data_session: (DataSession, None)
    account: AccountCredentials
    id: str
    op: str
    payload: dict
    execute_class_map: (dict, None)


class GraphBoundNode(BaseData):
    id: str
    name: str
    type: str
    method: (str, None)
    fields: dict
    local_values: (dict, None)
    inputs: dict
    outputs: dict
    published_outputs: dict


class ExecuteGraphRequest(BaseData):
    host: (str, None)
    data_session: (DataSession, None)
    account: AccountCredentials
    id: str


class ConnectionSpec(BaseData):
    host: (str, None)
    account: AccountCredentials
    data_session: DataSession
    cache_path: (str, None)
    execute_class_map: (dict, None)


class ProjectRegistration(BaseData):
    root: str
    graph_ids: list[str]


class ProjectInventory(BaseData):
    projects: list[ProjectRegistration]


class GraphAssociation(BaseData):
    host: str
    account_email: str
    local_root: str
    graph_id: str


class GetNodeRequest(BaseData):
    host: (str, None)
    data_session: (DataSession, None)
    account: AccountCredentials
    id: str


class ListGraphsRequest(BaseData):
    host: (str, None)
    data_session: (DataSession, None)
    account: AccountCredentials


class ListNodesRequest(ListGraphsRequest):
    id: str


class DownloadGraphRequest(BaseData):
    host: (str, None)
    data_session: (DataSession, None)
    account: AccountCredentials
    id: str
    destination: str


class UploadGraphRequest(BaseData):
    host: (str, None)
    data_session: (DataSession, None)
    account: AccountCredentials
    source: str
    name: str


class UploadGraphFileRequest(BaseData):
    host: (str, None)
    data_session: (DataSession, None)
    account: AccountCredentials
    id: str
    source: str
    path: str


class NodeRecord(BaseData):
    id: str
    name: str
    type: str

    @staticmethod
    def resolve_cache_path(graph, node_type, reference):
        entries = {
            node_id: LocalNodeEntry(node) for node_id, node in graph.items()
        }
        if reference in entries:
            matches = [reference] if entries[reference].clas == node_type else []
        else:
            matches = [
                node_id for node_id, node in entries.items()
                if node.clas == node_type and node.name == reference
            ]
        if len(matches) != 1:
            raise ValueError("node_selection_ambiguous_or_missing")
        return entries[matches[0]].settings.cache_path


class ProfileFields(BaseData):
    title: str
    count: int


class NodeDetail(NodeRecord):
    data: ProfileFields


class NodeDependencies(BaseData):
    set_data: ProfileFields


class GraphNodeEntry(BaseData):
    name: str
    clas: str
    dependencies: NodeDependencies


class GraphSnapshot(BaseData):
    graph: dict


class GraphReadResult(BaseData):
    status: str
    result: GraphSnapshot


class DownloadTicket(BaseData):
    ticket_id: str
    status: str


class PreparedDownload(BaseData):
    status: str
    policy_reason_code: str
    retry_after_s: int
    ticket: DownloadTicket


class DownloadTicketResult(BaseData):
    status: str
    ticket: DownloadTicket


class DownloadBytesResult(BaseData):
    status: str
    b64: str
    artifact_size: int
    artifact_sha256: str


class GraphDownloadReceipt(BaseData):
    graph_id: str
    path: str
    size: int
    sha256: str


class GraphUploadReceipt(BaseData):
    size: int
    sha256: str


class UploadSession(BaseData):
    upload_id: str
    status: str


class UploadResult(BaseData):
    status: str
    upload: UploadSession


class InstallResult(BaseData):
    status: str


class GraphRecord(BaseData):
    id: str
    name: str


class GraphListRow(BaseData):
    graph_id: str
    graph_name: str
    owner_subject: str
    root_path: str


class GraphListResult(BaseData):
    status: str
    graph_nodes: list[GraphListRow]


class GraphRegistrationResult(BaseData):
    status: str
    graph_id: (str, None)
    error: (str, None)


class GraphFileResult(BaseData):
    status: str
    files_created: bool


class CreatedNodeResult(BaseData):
    node_id: str


class GraphOperationResult(BaseData):
    status: str
    result: CreatedNodeResult


class LocalGraphRow(BaseData):
    name: str
    owner: str


class LocalGraphIndex(BaseData):
    graphs: dict


class LocalNodeDataSession(BaseData):
    root: str


class LocalNodeSettings(BaseData):
    data_session: LocalNodeDataSession
    cache_path: str


class LocalNodeDependencies(BaseData):
    set_data: (dict, None)


class LocalNodeEntry(BaseData):
    name: str
    clas: str
    settings: LocalNodeSettings
    dependencies: LocalNodeDependencies


class LocalGraphSave(BaseData):
    nodes: list[dict]
