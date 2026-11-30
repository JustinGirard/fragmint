"""Stateless, destination-specific graph registration and selection."""

import hashlib
from pathlib import Path
from urllib.parse import urlsplit

from nodejobs.dependencies.BaseData import BaseData
from nodejobs.dependencies.BaseSession import DataSession
from nodejobs.dependencies.CachingComponent import CachingComponent

from .models import (
    GraphAssociation, LocalGraphRow, ProjectInventory, ProjectRegistration,
)


class GraphRegistry:
    @staticmethod
    def cache(root, cache_path):
        return CachingComponent({
            CachingComponent.data_session: DataSession({
                DataSession.f_root: str(Path(root).resolve()),
                DataSession.f_unlocked: True,
            }),
            CachingComponent.cache_path: cache_path,
        })

    @staticmethod
    def registration_root():
        try:
            root = BaseData({}).do_env_mapping("<<FRAGMINT_ROOT>>")
        except ValueError as exc:
            if not str(exc).startswith(
                "Missing required environment variable: 'FRAGMINT_ROOT'"
            ):
                raise
            root = Path.home() / ".fragmint"
        return Path(root).resolve()

    @staticmethod
    def select(*args):
        raise NotImplementedError("graph_registry_select")

    @staticmethod
    def bind(*args):
        raise NotImplementedError("graph_registry_bind")


class LocalGraphRegistry(GraphRegistry):
    @staticmethod
    def default_graph_path(registration_root, project_root, account_email):
        graph_id = "default-" + hashlib.sha256(
            account_email.strip().lower().encode()
        ).hexdigest()[:24]
        graph_root, row = LocalGraphRegistry.select(
            registration_root, project_root, graph_id, account_email
        )
        graph_path = graph_root / "executions" / f"{row.name}.json"
        if not graph_path.is_file():
            raise FileNotFoundError(graph_path)
        return graph_path

    @staticmethod
    def _index(project_root):
        cache = GraphRegistry.cache(project_root, ".fragmint-client/graph_index")
        rows = cache.load_cache_path("graphs.json")
        if rows is None:
            if (Path(project_root) / ".fragmint-index").is_dir():
                raise RuntimeError("legacy_local_graph_migration_required")
            raise RuntimeError("local_graph_index_missing")
        return cache, {
            graph_id: LocalGraphRow(row) for graph_id, row in rows.items()
        }

    @staticmethod
    def _inventory(registration_root):
        cache = GraphRegistry.cache(registration_root, "registrations")
        stored = cache.load_cache_path("projects.json")
        return cache, ProjectInventory(stored) if stored is not None else None

    @staticmethod
    def register(registration_root, project_root, graph_id):
        project = str(Path(project_root).resolve())
        _, rows = LocalGraphRegistry._index(project)
        if graph_id not in rows:
            raise KeyError(graph_id)
        if not (Path(project) / ".fragmint-client" / "graphs" / graph_id).is_dir():
            raise FileNotFoundError(graph_id)
        cache, inventory = LocalGraphRegistry._inventory(registration_root)
        projects = [] if inventory is None else list(inventory.projects)
        matching = [entry for entry in projects if entry.root == project]
        if len(matching) > 1:
            raise ValueError("duplicate_local_project_registration")
        if matching:
            entry = matching[0]
            if graph_id not in entry.graph_ids:
                entry.graph_ids = [*entry.graph_ids, graph_id]
        else:
            projects.append(ProjectRegistration({
                ProjectRegistration.root: project,
                ProjectRegistration.graph_ids: [graph_id],
            }))
        expected = ProjectInventory({ProjectInventory.projects: projects})
        cache.save_cache_path("projects.json", expected)
        if ProjectInventory(cache.load_cache_path("projects.json")) != expected:
            raise RuntimeError("local_registration_readback_failed")
        return expected

    @staticmethod
    def select(registration_root, project_root, graph_id, account_email):
        project = str(Path(project_root).resolve())
        _, inventory = LocalGraphRegistry._inventory(registration_root)
        if inventory is None or len([
            entry for entry in inventory.projects
            if entry.root == project and graph_id in entry.graph_ids
        ]) != 1:
            raise ValueError("local_project_not_registered")
        _, rows = LocalGraphRegistry._index(project)
        if graph_id not in rows:
            raise KeyError(graph_id)
        row = rows[graph_id]
        if row.owner != account_email.strip().lower():
            raise PermissionError(graph_id)
        graph_root = Path(project) / ".fragmint-client" / "graphs" / graph_id
        if not graph_root.is_dir():
            raise FileNotFoundError(graph_root)
        return graph_root, row

    @staticmethod
    def bind(registration_root, project_root, graph_id, account_email):
        return LocalGraphRegistry.select(
            registration_root, project_root, graph_id, account_email
        )


class HttpGraphRegistry(GraphRegistry):
    @staticmethod
    def _identity(host, email, local_root):
        parsed = urlsplit(host)
        if (parsed.scheme != "http" or not parsed.hostname or parsed.port is None
                or parsed.path not in ("", "/") or parsed.query or parsed.fragment
                or parsed.username or parsed.password):
            raise ValueError("invalid_http_host")
        normalized_host = f"http://{parsed.hostname.lower()}:{parsed.port}"
        account = email.strip().lower()
        project = str(Path(local_root).resolve())
        filename = hashlib.sha256(
            f"{normalized_host}:{account}:{project}".encode()
        ).hexdigest()
        return normalized_host, account, project, f"association-{filename}.json"

    @staticmethod
    def select(registration_root, host, email, local_root):
        normalized_host, account, project, filename = (
            HttpGraphRegistry._identity(host, email, local_root)
        )
        cache = GraphRegistry.cache(
            registration_root, "fragmint/remote_graph_associations"
        )
        stored = cache.load_cache_path(filename)
        if stored is None:
            raise ValueError("remote_graph_binding_missing")
        record = GraphAssociation(stored)
        if (record.host != normalized_host or record.account_email != account
                or record.local_root != project):
            raise ValueError("remote_graph_binding_mismatch")
        return record

    @staticmethod
    def bind(registration_root, host, email, local_root, graph_id):
        normalized_host, account, project, filename = (
            HttpGraphRegistry._identity(host, email, local_root)
        )
        cache = GraphRegistry.cache(
            registration_root, "fragmint/remote_graph_associations"
        )
        record = GraphAssociation({
            GraphAssociation.host: normalized_host,
            GraphAssociation.account_email: account,
            GraphAssociation.local_root: project,
            GraphAssociation.graph_id: graph_id,
        })
        previous = cache.load_cache_path(filename)
        if previous is not None and GraphAssociation(previous) != record:
            raise ValueError("remote_graph_binding_conflict")
        cache.save_cache_path(filename, record)
        if GraphAssociation(cache.load_cache_path(filename)) != record:
            raise RuntimeError("remote_graph_binding_readback_failed")
        return record
