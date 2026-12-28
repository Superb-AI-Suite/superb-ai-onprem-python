"""
This module defines the DataService class for handling data-related operations.

Classes:
    DataService: A service class that provides methods for data management operations.
"""
from typing import (
    Optional, List, Union,
)

from spb_onprem.base_service import BaseService
from spb_onprem._deprecation import warn_deprecated
from spb_onprem.base_types import (
    Undefined,
    UndefinedType,
)
from .queries import Queries
from .entities import (
    Data,
    AnnotationVersion,
    Frame,
    DataMeta,
    DataAnnotationStat,
    Scene,
)
from .enums import (
    DataStatus,
)
from .params import (
    DataListFilter,
    deletion_data_filter,
    warn_frame_deprecation,
)
from spb_onprem.activities.deletion import (
    DeletionActivityType,
    require_id,
    start_deletion_activity,
)
from spb_onprem.activities.entities import ActivityHistory
from spb_onprem.exceptions import BadParameterError

_ANNOTATION_STATS_DEPRECATED = (
    "annotation_stats is deprecated. Server v1.2.0 and later ignores this value; counts are computed by the server "
    "from the latest annotation. It will be removed in SDK 4.0."
)


class DataService(BaseService):
    """
    Service class for handling data-related operations.
    """
    
    def get_data(
        self,
        dataset_id: str,
        data_id: str,
    ):
        """Get a data by id or key.

        Args:
            dataset_id (str): The dataset id.
            data_id (Union[ str, UndefinedType ], optional): The id of the data. Defaults to Undefined.

        Raises:
            BadParameterError: Either data_id or key must be provided.

        Returns:
            Data: The data.
        """
        if dataset_id is None:
            raise BadParameterError("dataset_id is required.")
        if data_id is None:
            raise BadParameterError("data_id is required.")

        response = self.request_gql(
            Queries.GET,
            Queries.GET["variables"](
                dataset_id=dataset_id,
                data_id=data_id,
            )
        )

        return Data.model_validate(response)

    def get_data_by_key(
        self,
        dataset_id: str,
        data_key: str,
    ):
        """Get a data by key.

        Args:
            dataset_id (str): The dataset id.
            data_key (str): The key of the data.

        Returns:
            Data: The data.
        """
        if dataset_id is None:
            raise BadParameterError("dataset_id is required.")
        if data_key is None:
            raise BadParameterError("data_key is required.")
        response = self.request_gql(
            Queries.GET,
            Queries.GET["variables"](dataset_id=dataset_id, data_key=data_key)
        )
        return Data.model_validate(response)

    def get_data_list(
        self,
        dataset_id: str,
        data_filter: Optional[DataListFilter] = None,
        cursor: Optional[str] = None,
        length: int = 10,
        include_selected_frames: bool = False
    ):
        """Get data list of a dataset.

        The list is always ordered by ``createdAt``, oldest first, so paging with
        ``cursor`` does not skip or repeat data that is updated while you page.

        Args:
            dataset_id (str): The dataset id.
            data_filter (Optional[DataListFilter]): The filter to apply to the data.
                ``frames`` is deprecated: server v1.2.0 and later does not support frame index search and returns an error for a non-empty value.
            cursor (Optional[str]): The cursor to use for pagination.
            length (int): The length of the data to retrieve.
            include_selected_frames (bool): Deprecated: server v1.2.0 and later does not support frame index search and always returns an empty list. If True, returns selected frames as 4th element in tuple. Defaults to False.

        Returns:
            tuple: A tuple containing the data, the next cursor, the total count of data, 
                   and optionally selected_frames (if include_selected_frames=True).
        """
        warn_frame_deprecation(data_filter, include_selected_frames)
        if length > 50:
            raise ValueError("Length must be less than or equal to 50.")

        response = self.request_gql(
            Queries.GET_LIST,
            Queries.GET_LIST["variables"](
                dataset_id=dataset_id,
                data_filter=data_filter,
                cursor=cursor,
                length=length
            )
        )
        data_list = response.get("data", [])
        data = [Data.model_validate(data_dict) for data_dict in data_list]
        
        if include_selected_frames:
            selected_frames = response.get("selectedFrames", [])
            return (
                data,
                response.get("next", None),
                response.get("totalCount", 0),
                selected_frames,
            )
        
        return (
            data,
            response.get("next", None),
            response.get("totalCount", 0),
        )

    def get_data_id_list(
        self,
        dataset_id: str,
        data_filter: Optional[DataListFilter] = None,
        cursor: Optional[str] = None,
        length: int = 10,
        include_selected_frames: bool = False,
    ):
        """Get data id list of a dataset.

        The list is always ordered by ``createdAt``, oldest first, so paging with
        ``cursor`` does not skip or repeat data that is updated while you page.

        Args:
            dataset_id (str): The dataset id.
            data_filter (Optional[DataListFilter]): The filter to apply to the data.
                ``frames`` is deprecated: server v1.2.0 and later does not support frame index search and returns an error for a non-empty value.
            cursor (Optional[str]): The cursor to use for pagination.
            length (int): The length of the data to retrieve.
            include_selected_frames (bool): Deprecated: server v1.2.0 and later does not support frame index search and always returns an empty list. If True, returns selected frames as 4th element in tuple. Defaults to False.

        Returns:
            tuple: A tuple containing the data, the next cursor, the total count of data,
                   and optionally selected_frames (if include_selected_frames=True).
        """
        warn_frame_deprecation(data_filter, include_selected_frames)
        if length > 50:
            raise ValueError("Length must be less than or equal to 50.")

        response = self.request_gql(
            Queries.GET_ID_LIST,
            Queries.GET_ID_LIST["variables"](
                dataset_id=dataset_id,
                data_filter=data_filter,
                cursor=cursor,
                length=length
            )
        )
        data_list = response.get("data", [])
        data = [Data.model_validate(data_dict) for data_dict in data_list]

        if include_selected_frames:
            selected_frames = response.get("selectedFrames", [])
            return (
                data,
                response.get("next", None),
                response.get("totalCount", 0),
                selected_frames,
            )

        return (
            data,
            response.get("next", None),
            response.get("totalCount", 0),
        )

    def create_data(
        self,
        data: Data,
    ):
        """Create data in the dataset.

        Args:
            data (Data): The data object to create.

        Returns:
            Data: The created data.
        """
        response = self.request_gql(
            Queries.CREATE,
            Queries.CREATE["variables"](data)
        )
        return Data.model_validate(response)

    def update_data(
        self,
        dataset_id: str,
        data_id: str,
        key: Union[
            str,
            UndefinedType,
        ] = Undefined,
        meta: Union[
            List[DataMeta],
            UndefinedType,
        ] = Undefined,
        annotation_stats: Union[
            Optional[List[DataAnnotationStat]],
            UndefinedType,
        ] = Undefined,
    ):
        """Update a data.

        Since 3.0.0 this does not change the caption. Use ``update_data_caption``.

        .. deprecated:: 3.1.0
            ``annotation_stats``: server v1.2.0 and later ignores this value; counts are computed by the
            server from the latest annotation. Removed in SDK 4.0.

        Args:
            dataset_id (str): The dataset id.
            data_id (str): The data id.
            key (Union[str, UndefinedType], optional): The key of the data. Defaults to Undefined.
            meta (Union[List[DataMeta], UndefinedType], optional): The meta data. Defaults to Undefined.
            annotation_stats (Union[Optional[List[DataAnnotationStat]], UndefinedType], optional):
                Deprecated: server v1.2.0 and later ignores this value. The annotation stats. Defaults to Undefined.

        Returns:
            Data: The updated data.
        """
        if annotation_stats is not Undefined:
            warn_deprecated("update_data(): " + _ANNOTATION_STATS_DEPRECATED)
        response = self.request_gql(
            Queries.UPDATE,
            variables=Queries.UPDATE["variables"](
                dataset_id=dataset_id,
                data_id=data_id,
                key=key,
                meta=meta,
                annotation_stats=annotation_stats,
            )
        )
        data = Data.model_validate(response)
        return data

    def update_data_caption(
        self,
        dataset_id: str,
        data_id: str,
        caption: Optional[str],
    ) -> Data:
        """Set the caption of a data (mutation ``updateDataCaption``).

        The caption is one text field (``Data.caption``) with three states:
        ``None`` means no caption yet (a caption generator should fill it),
        ``""`` means "checked, nothing to write" (generators leave it alone
        unless told to overwrite; it is not searchable), and any other text is
        the caption, stored as given without trimming. Text that is only
        whitespace is stored as ``""`` by the platform. ``""`` is sent as is,
        not turned into ``None``.
        The platform updates the caption search on its own after the change.

        Args:
            dataset_id (str): The dataset id.
            data_id (str): The data id.
            caption (Optional[str]): The new caption; None for no caption yet,
                or "" for checked with nothing to write.

        Raises:
            BadParameterError: If dataset_id or data_id is missing, or caption
                is neither a string nor None.

        Returns:
            Data: The updated data.
        """
        response = self.request_gql(
            Queries.UPDATE_CAPTION,
            variables=Queries.UPDATE_CAPTION["variables"](
                dataset_id=dataset_id,
                data_id=data_id,
                caption=caption,
            ),
        )
        return Data.model_validate(response)

    def remove_data_from_slice(
        self,
        dataset_id: str,
        data_id: Optional[str] = None,
        slice_id: Optional[str] = None,
        *,
        data_ids: Optional[List[str]] = None,
        data_filter: Optional[Union[DataListFilter, dict]] = None,
    ) -> ActivityHistory:
        """Start removing data from a slice.

        Since 2.0.0 this starts a ``REMOVE_DATA_FROM_SLICE`` activity instead of
        removing the data at once. The activity only takes the data out of the
        slice and deletes no files; the slice annotation records stay until the
        slice (DELETE_SLICE) or the dataset (DELETE_DATASET) is deleted. Pass
        exactly one of ``data_id``,
        ``data_ids`` or ``data_filter``; one call starts one activity for all
        of them. To block until it ends, use ``ActivityService.wait_for_activity``.
        A caller who is not an admin of the dataset (Owner, WorkspaceAdmin or
        DATASET-ADMIN) submits it as AWAITING_APPROVAL.
        The data are found when the activity runs; if none match, it succeeds
        without changing anything.

        Args:
            dataset_id (str): The dataset id.
            data_id (Optional[str]): One data id.
            slice_id (str): The slice id. Required.
            data_ids (Optional[List[str]]): Several data ids.
            data_filter (Optional[DataListFilter | dict]): The data to remove.
                It is limited to the slice by the activity. A filter with only
                ``not`` selects all the other data in the slice.

        Raises:
            BadParameterError: If dataset_id or slice_id is missing.
            BadDeletionTargetError: If none or several of data_id, data_ids and
                data_filter are given, or they are empty (also a ValueError).

        Returns:
            ActivityHistory: The started activity.
        """
        require_id(dataset_id, "dataset_id")
        require_id(slice_id, "slice_id")
        warn_frame_deprecation(data_filter)
        parameters = {
            "dataset_id": dataset_id,
            "slice_id": slice_id,
            "data_filter": deletion_data_filter(
                data_id=data_id, data_ids=data_ids, data_filter=data_filter
            ),
        }
        # Slice-scoped: send the slice as startJob(sliceId) too, so the run conf's
        # slice_id is this slice and not an empty value from the server.
        return start_deletion_activity(
            self,
            dataset_id,
            DeletionActivityType.REMOVE_DATA_FROM_SLICE,
            parameters,
            slice_id=slice_id,
        )
    
    def add_data_to_slice(
        self,
        dataset_id: str,
        data_id: str,
        slice_id: str,
    ):
        """Add a data to a slice.

        Args:
            dataset_id (str): The dataset id.
            data_id (str): The data id.
            slice_id (str): The slice id.

        Returns:
            Data: The updated data.
        """
        response = self.request_gql(
            Queries.ADD_TO_SLICE,
            Queries.ADD_TO_SLICE["variables"](dataset_id=dataset_id, data_id=data_id, slice_id=slice_id)
        )
        data = Data.model_validate(response)
        return data
    
    def delete_data(
        self,
        dataset_id: str,
        data_id: Optional[str] = None,
        *,
        data_ids: Optional[List[str]] = None,
        data_filter: Optional[Union[DataListFilter, dict]] = None,
    ) -> ActivityHistory:
        """Start deleting data.

        Since 2.0.0 this starts a ``DELETE_DATA`` activity instead of deleting
        the data at once. The activity deletes the data with their files
        (annotations, slice annotations, thumbnails and scene contents). Pass
        exactly one of ``data_id``, ``data_ids`` or ``data_filter``; one call
        starts one activity for all of them. To block until it ends, use
        ``ActivityService.wait_for_activity``. A caller who is not an admin of
        the dataset (Owner, WorkspaceAdmin or DATASET-ADMIN) submits it as
        AWAITING_APPROVAL.
        The data are found when the activity runs; if none match, it succeeds
        without changing anything.

        Args:
            dataset_id (str): The dataset id.
            data_id (Optional[str]): One data id.
            data_ids (Optional[List[str]]): Several data ids.
            data_filter (Optional[DataListFilter | dict]): The data to delete.
                It must have a condition; an empty filter is refused. A filter
                with only ``not`` selects all the other data.

        Raises:
            BadParameterError: If dataset_id is missing.
            BadDeletionTargetError: If none or several of data_id, data_ids and
                data_filter are given, or they are empty (also a ValueError).

        Returns:
            ActivityHistory: The started activity.
        """
        require_id(dataset_id, "dataset_id")
        warn_frame_deprecation(data_filter)
        parameters = {
            "dataset_id": dataset_id,
            "data_filter": deletion_data_filter(
                data_id=data_id, data_ids=data_ids, data_filter=data_filter
            ),
        }
        return start_deletion_activity(
            self, dataset_id, DeletionActivityType.DELETE_DATA, parameters
        )

    def update_annotation(
        self,
        dataset_id: str,
        data_id: str,
        meta: Union[
            dict,
            UndefinedType
        ] = Undefined,
    ):
        """Update an annotation.

        Args:
            dataset_id (str): The dataset id.
            data_id (str): The data id.
            meta (dict): The meta of the annotation.

        Returns:
            Data: The updated data.
        """
        response = self.request_gql(
            Queries.UPDATE_ANNOTATION,
            Queries.UPDATE_ANNOTATION["variables"](
                dataset_id=dataset_id,
                data_id=data_id,
                meta=meta,
            )
        )
        data = Data.model_validate(response)
        return data

    def insert_annotation_version(
        self,
        dataset_id: str,
        data_id: str,
        version: AnnotationVersion,
    ):
        """Insert an annotation version.

        Args:
            dataset_id (str): The dataset id.
            data_id (str): The data id.
            version (AnnotationVersion): The annotation version.

        Returns:
            Data: The updated data.
        """
        if dataset_id is None:
            raise BadParameterError("dataset_id is required.")
        if data_id is None:
            raise BadParameterError("data_id is required.")
        if version is None:
            raise BadParameterError("version is required.")
        
        response = self.request_gql(
            Queries.INSERT_ANNOTATION_VERSION,
            Queries.INSERT_ANNOTATION_VERSION["variables"](
                dataset_id=dataset_id,
                data_id=data_id,
                version=version,
            )
        )
        data = Data.model_validate(response)
        return data

    def update_annotation_version(
        self,
        dataset_id: str,
        data_id: str,
        version_id: str,
        channels: Union[List[str], UndefinedType, None] = Undefined,
        version: Union[str, UndefinedType, None] = Undefined,
        meta: Union[dict, UndefinedType, None] = Undefined,
        content_id: Union[str, UndefinedType, None] = Undefined,
    ):
        """Update an annotation version.

        Args:
            dataset_id (str): The dataset id.
            data_id (str): The data id.
            version_id (str): The annotation version id.
            channels (Union[List[str], UndefinedType, None], optional): The channels. Defaults to Undefined.
            version (Union[str, UndefinedType, None], optional): The version. Defaults to Undefined.
            meta (Union[dict, UndefinedType, None], optional): The meta. Defaults to Undefined.

        Returns:
            Data: The updated data.
        """
        if dataset_id is None:
            raise BadParameterError("dataset_id is required.")
        if data_id is None:
            raise BadParameterError("data_id is required.")
        if version_id is None:
            raise BadParameterError("version_id is required.")
        
        response = self.request_gql(
            Queries.UPDATE_ANNOTATION_VERSION,
            Queries.UPDATE_ANNOTATION_VERSION["variables"](
                dataset_id=dataset_id,
                data_id=data_id,
                version_id=version_id,
                channels=channels,
                version=version,
                meta=meta,
                content_id=content_id,
            )
        )
        data = Data.model_validate(response)
        return data
    
    def delete_annotation_version(
        self,
        dataset_id: str,
        data_id: str,
        version_id: str,
    ):
        """Delete an annotation version.

        Args:
            dataset_id (str): The dataset id.
            data_id (str): The data id.
            version_id (str): The version id.

        Returns:
            Data: The updated data.
        """
        response = self.request_gql(
            Queries.DELETE_ANNOTATION_VERSION,
            Queries.DELETE_ANNOTATION_VERSION["variables"](
                dataset_id=dataset_id,
                data_id=data_id,
                version_id=version_id,
            )
        )
        data = Data.model_validate(response)
        return data

    def update_slice_annotation(
        self,
        dataset_id: str,
        data_id: str,
        slice_id: str,
        meta: dict,
    ):
        """Update a slice annotation.

        Args:
            dataset_id (str): The dataset id.
            data_id (str): The data id.
            slice_id (str): The slice id.
            meta (dict): The meta of the slice annotation.

        Returns:
            Data: The updated data.
        """
        response = self.request_gql(
            Queries.UPDATE_SLICE_ANNOTATION,
            Queries.UPDATE_SLICE_ANNOTATION["variables"](
                dataset_id=dataset_id,
                data_id=data_id,
                slice_id=slice_id,
                meta=meta,
            )
        )
        data = Data.model_validate(response)
        return data

    def insert_slice_annotation_version(
        self,
        dataset_id: str,
        data_id: str,
        slice_id: str,
        version: AnnotationVersion,
    ):
        """Insert a slice annotation version.

        Args:
            dataset_id (str): The dataset id.
            data_id (str): The data id.
            slice_id (str): The slice id.
            version (AnnotationVersion): The annotation version.

        Returns:
            Data: The updated data.
        """
        if dataset_id is None:
            raise BadParameterError("dataset_id is required.")
        if data_id is None:
            raise BadParameterError("data_id is required.")
        if slice_id is None:
            raise BadParameterError("slice_id is required.")
        if version is None:
            raise BadParameterError("version is required.")
        
        response = self.request_gql(
            Queries.INSERT_SLICE_ANNOTATION_VERSION,
            Queries.INSERT_SLICE_ANNOTATION_VERSION["variables"](
                dataset_id=dataset_id,
                data_id=data_id,
                slice_id=slice_id,
                version=version,
            )
        )
        data = Data.model_validate(response)
        return data

    def update_slice_annotation_version(
        self,
        dataset_id: str,
        data_id: str,
        slice_id: str,
        version_id: str,
        channels: Union[List[str], UndefinedType, None] = Undefined,
        version: Union[str, UndefinedType, None] = Undefined,
        meta: Union[dict, UndefinedType, None] = Undefined,
        content_id: Union[str, UndefinedType, None] = Undefined,
    ):
        """Update a slice annotation version.

        Args:
            dataset_id (str): The dataset id.
            data_id (str): The data id.
            slice_id (str): The slice id.
            version_id (str): The annotation version id.
            channels (Union[List[str], UndefinedType, None], optional): The channels. Defaults to Undefined.
            version (Union[str, UndefinedType, None], optional): The version. Defaults to Undefined.
            meta (Union[dict, UndefinedType, None], optional): The meta. Defaults to Undefined.

        Returns:
            Data: The updated data.
        """
        if dataset_id is None:
            raise BadParameterError("dataset_id is required.")
        if data_id is None:
            raise BadParameterError("data_id is required.")
        if slice_id is None:
            raise BadParameterError("slice_id is required.")
        if version_id is None:
            raise BadParameterError("version_id is required.")
        
        response = self.request_gql(
            Queries.UPDATE_SLICE_ANNOTATION_VERSION,
            Queries.UPDATE_SLICE_ANNOTATION_VERSION["variables"](
                dataset_id=dataset_id,
                data_id=data_id,
                slice_id=slice_id,
                version_id=version_id,
                channels=channels,
                version=version,
                meta=meta,
                content_id=content_id,
            )
        )
        data = Data.model_validate(response)
        return data

    def overwrite_slice_annotation_version_content(
        self,
        dataset_id: str,
        data_id: str,
        slice_id: str,
        version_id: str,
        annotation: Union[dict, list, bytes],
        content_type: str = "application/json",
    ) -> str:
        """Overwrite the file of a slice annotation version in place, like the web editor.

        The version keeps its content ID, so no new content is created and no
        old one is left behind (unlike creating a content and calling
        ``update_slice_annotation_version(content_id=...)``).

        Args:
            dataset_id (str): The dataset id.
            data_id (str): The data id.
            slice_id (str): The slice id.
            version_id (str): The slice annotation version id.
            annotation (dict | list | bytes): The new file: JSON data, or bytes
                of ``content_type``.
            content_type (str): The MIME type of bytes. JSON data is always
                sent as "application/json".

        Raises:
            BadParameterError: If an id is missing, or the data, slice, version
                or its content is not found.

        Returns:
            str: The content ID that was overwritten (unchanged).
        """
        for name, value in (("dataset_id", dataset_id), ("data_id", data_id),
                            ("slice_id", slice_id), ("version_id", version_id)):
            if value is None:
                raise BadParameterError(f"{name} is required.")
        data = self.get_data(dataset_id=dataset_id, data_id=data_id)
        entry = next((item for item in (data.slices or []) if item.id == slice_id), None)
        if entry is None:
            raise BadParameterError(f"data {data_id} is not in slice {slice_id}.")
        versions = (entry.annotation.versions if entry.annotation else None) or []
        version = next((item for item in versions if item.id == version_id), None)
        if version is None:
            raise BadParameterError(f"slice {slice_id} of data {data_id} has no annotation version {version_id}.")
        if version.content is None or not version.content.id:
            raise BadParameterError(f"annotation version {version_id} has no content to overwrite.")

        # Imported here: the contents module is a sibling service.
        from spb_onprem.contents.service import ContentService

        contents = ContentService()
        if isinstance(annotation, (bytes, bytearray)):
            return contents.update_content_with_data(version.content.id, bytes(annotation), content_type)
        return contents.update_json_content(version.content.id, annotation)

    def delete_slice_annotation_version(
        self,
        dataset_id: str,
        data_id: str,
        slice_id: str,
        id: str,
    ):
        """Delete a slice annotation version.

        Args:
            dataset_id (str): The dataset id.
            data_id (str): The data id.
            slice_id (str): The slice id.
            id (str): The annotation version id.

        Returns:
            Data: The updated data.
        """
        if dataset_id is None:
            raise BadParameterError("dataset_id is required.")
        if data_id is None:
            raise BadParameterError("data_id is required.")
        if slice_id is None:
            raise BadParameterError("slice_id is required.")
        if id is None:
            raise BadParameterError("id is required.")
        
        response = self.request_gql(
            Queries.DELETE_SLICE_ANNOTATION_VERSION,
            Queries.DELETE_SLICE_ANNOTATION_VERSION["variables"](
                dataset_id=dataset_id,
                data_id=data_id,
                slice_id=slice_id,
                id=id,
            )
        )
        data = Data.model_validate(response)
        return data

    def change_data_status(
        self,
        dataset_id: str,
        data_id: str,
        slice_id: str,
        status: DataStatus,
    ):
        """Change the status of a data slice.


        .. deprecated:: 3.1.0
            Not supported by server v1.2.0 and later (the call fails with a server error).
            Removed in SDK 4.0.

        Args:
            dataset_id (str): The dataset id.
            data_id (str): The data id.
            slice_id (str): The slice id.
            status (DataStatus): The new status.

        Returns:
            Data: The updated data.
        """
        warn_deprecated(
            "change_data_status() is deprecated: server v1.2.0 and later does not support changing slice data status, "
            "and the call fails with a server error. It will be removed in SDK 4.0.",
        )
        if dataset_id is None:
            raise BadParameterError("dataset_id is required.")
        if data_id is None:
            raise BadParameterError("data_id is required.")
        if slice_id is None:
            raise BadParameterError("slice_id is required.")
        if status is None:
            raise BadParameterError("status is required.")
        
        response = self.request_gql(
            Queries.CHANGE_DATA_STATUS,
            Queries.CHANGE_DATA_STATUS["variables"](
                dataset_id=dataset_id,
                data_id=data_id,
                slice_id=slice_id,
                status=status,
            )
        )
        data = Data.model_validate(response)
        return data

    def change_data_labeler(
        self,
        dataset_id: str,
        data_id: str,
        slice_id: str,
        labeler: Optional[str],
    ):
        """Change the labeler of a data slice.


        .. deprecated:: 3.1.0
            Not supported by server v1.2.0 and later (the call fails with a server error).
            Removed in SDK 4.0.

        Args:
            dataset_id (str): The dataset id.
            data_id (str): The data id.
            slice_id (str): The slice id.
            labeler (Optional[str]): The labeler id. None to unassign.

        Returns:
            Data: The updated data.
        """
        warn_deprecated(
            "change_data_labeler() is deprecated: server v1.2.0 and later does not support changing the slice data labeler, "
            "and the call fails with a server error. It will be removed in SDK 4.0.",
        )
        if dataset_id is None:
            raise BadParameterError("dataset_id is required.")
        if data_id is None:
            raise BadParameterError("data_id is required.")
        if slice_id is None:
            raise BadParameterError("slice_id is required.")
        
        response = self.request_gql(
            Queries.CHANGE_DATA_LABELER,
            Queries.CHANGE_DATA_LABELER["variables"](
                dataset_id=dataset_id,
                data_id=data_id,
                slice_id=slice_id,
                labeler=labeler,
            )
        )
        data = Data.model_validate(response)
        return data

    def change_data_reviewer(
        self,
        dataset_id: str,
        data_id: str,
        slice_id: str,
        reviewer: Optional[str],
    ):
        """Change the reviewer of a data slice.


        .. deprecated:: 3.1.0
            Not supported by server v1.2.0 and later (the call fails with a server error).
            Removed in SDK 4.0.

        Args:
            dataset_id (str): The dataset id.
            data_id (str): The data id.
            slice_id (str): The slice id.
            reviewer (Optional[str]): The reviewer id. None to unassign.

        Returns:
            Data: The updated data.
        """
        warn_deprecated(
            "change_data_reviewer() is deprecated: server v1.2.0 and later does not support changing the slice data reviewer, "
            "and the call fails with a server error. It will be removed in SDK 4.0.",
        )
        if dataset_id is None:
            raise BadParameterError("dataset_id is required.")
        if data_id is None:
            raise BadParameterError("data_id is required.")
        if slice_id is None:
            raise BadParameterError("slice_id is required.")
        
        response = self.request_gql(
            Queries.CHANGE_DATA_REVIEWER,
            Queries.CHANGE_DATA_REVIEWER["variables"](
                dataset_id=dataset_id,
                data_id=data_id,
                slice_id=slice_id,
                reviewer=reviewer,
            )
        )
        data = Data.model_validate(response)
        return data

    def update_data_slice(
        self,
        dataset_id: str,
        data_id: str,
        slice_id: str,
        meta: Union[
            Optional[dict],
            UndefinedType
        ] = Undefined,
        annotation_stats: Union[
            Optional[List[DataAnnotationStat]],
            UndefinedType
        ] = Undefined,
    ):
        """Update the metadata of a data slice.

        .. deprecated:: 3.1.0
            ``annotation_stats``: server v1.2.0 and later ignores this value; counts are computed by the
            server from the latest annotation. Removed in SDK 4.0.

        Args:
            dataset_id (str): The dataset id.
            data_id (str): The data id.
            slice_id (str): The slice id.
            meta (dict): The meta of the data slice.
            annotation_stats (Union[Optional[List[DataAnnotationStat]], UndefinedType], optional):
                Deprecated: server v1.2.0 and later ignores this value. The annotation stats. Defaults to Undefined.

        Returns:
            Data: The updated data.
        """
        if annotation_stats is not Undefined:
            warn_deprecated("update_data_slice(): " + _ANNOTATION_STATS_DEPRECATED)
        if dataset_id is None:
            raise BadParameterError("dataset_id is required.")
        if data_id is None:
            raise BadParameterError("data_id is required.")
        if slice_id is None:
            raise BadParameterError("slice_id is required.")
        
        response = self.request_gql(
            Queries.UPDATE_DATA_SLICE,
            Queries.UPDATE_DATA_SLICE["variables"](
                dataset_id=dataset_id,
                data_id=data_id,
                slice_id=slice_id,
                meta=meta,
                annotation_stats=annotation_stats,
            )
        )
        data = Data.model_validate(response)
        return data

    def update_frames(
        self,
        dataset_id: str,
        data_id: str,
        frames: Union[List[Frame], UndefinedType, None] = Undefined,  
    ):
        """Update frames of selected data.
        Args:
            dataset_id (str): dataset id which the data belongs to
            data_id (str): data id to be updated
            frames (list[Frame]): list of frames to be updated  
            
        Returns:
            Data: The updated data.
        """
        if dataset_id is None:
            raise BadParameterError("dataset_id is required.")
        if data_id is None:
            raise BadParameterError("data_id is required.")

        response = self.request_gql(
            Queries.UPDATE_FRAMES,
            Queries.UPDATE_FRAMES["variables"](
                dataset_id=dataset_id,
                data_id=data_id,
                frames=frames,
            )
        )
        data = Data.model_validate(response)
        return data

    def update_tags(
        self,
        dataset_id: str,
        slice_id: str,
        data_id: str,
        tags: Union[List[str], UndefinedType, None] = Undefined,
    ):
        """Update tags of selected data slice.
        Args:
            dataset_id (str): dataset id which the data belongs to
            slice_id (str): slice id which the data belongs to
            data_id (str): data id to be updated
            tags (list[str]): list of tags to be updated  
            
        Returns:
            Data: The updated data.
        """
        if dataset_id is None:
            raise BadParameterError("dataset_id is required.")
        if slice_id is None:
            raise BadParameterError("slice_id is required.")
        if data_id is None:
            raise BadParameterError("data_id is required.")

        response = self.request_gql(
            Queries.UPDATE_TAGS,
            Queries.UPDATE_TAGS["variables"](
                dataset_id=dataset_id,
                slice_id=slice_id,
                data_id=data_id,
                tags=tags,
            )
        )
        data = Data.model_validate(response)
        return data

    def update_scene(
        self,
        dataset_id: str,
        data_id: str,
        scene: Scene,
    ):
        """Update scene of selected data.

        Args:
            dataset_id (str): The dataset id which the data belongs to.
            data_id (str): The data id to be updated.
            scene (Scene): The scene to be updated. Must include scene.id and scene.type.

        Returns:
            Data: The updated data.

        Raises:
            BadParameterError: If required parameters are missing.
        """
        if dataset_id is None:
            raise BadParameterError("dataset_id is required.")
        if data_id is None:
            raise BadParameterError("data_id is required.")
        if scene is None:
            raise BadParameterError("scene is required.")

        response = self.request_gql(
            Queries.UPDATE_SCENE,
            Queries.UPDATE_SCENE["variables"](
                dataset_id=dataset_id,
                data_id=data_id,
                scene=scene,
            )
        )
        data = Data.model_validate(response)
        return data
