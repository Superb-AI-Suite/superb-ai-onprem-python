from spb_onprem.activities.params import (
    get_activities_params,
    get_activity_params,

    create_activity_params,
    update_activity_params,
    delete_activity_params,

    start_activity_params,
    update_activity_history_params,
    get_activity_history_params,
    get_activity_histories_params,
    get_activity_history_task_detail_params,
    get_activity_history_task_log_download_params,
    get_activity_history_task_log_params,
    get_activity_history_task_monitoring_params,
    get_activity_history_task_rendered_templates_params,
)

class Schemas:
    """Schemas for activities queries
    """
    ACTIVITY = '''
        id
        name
        description
        type
        datasetId
        progressSchema {
            key
            type
            required
            default
        }
        parameterSchema {
            key
            type
            required
            default
        }
        settings
        meta
        createdAt
        createdBy
        updatedAt
        updatedBy
    '''
    ACTIVITY_HISTORY = '''
        id
        jobId
        status
        datasetId
        parameters
        progress
        createdAt
        createdBy
        updatedAt
        updatedBy
        meta
    '''

    TASK_MONITORING = '''
        runType
        runId
        available
        runState
        rawRunState
        linkedRun {
            runType
            runId
        }
        nodes {
            id
            taskId
            label
            kind
            state
            instanceCount
            instances {
                id
                taskId
                label
                kind
                state
                rawState
                durationSeconds
                startedAt
                endedAt
                attempt
                taskRunIndex
            }
        }
        edges {
            id
            source
            target
        }
    '''

    TASK_DETAIL = '''
        availability
        taskId
        taskRunIndex
        label
        state
        rawState
        operator
        triggerRule
        startedAt
        endedAt
        durationSeconds
        attempt
        maxAttempts
        runtime {
            executor
            queue
            pool
            poolSlots
            hostname
            unixname
            pid
            priorityWeight
            queuedAt
            scheduledAt
            externalExecutorId
            kubernetes {
                podName
                namespace
                image
                containerName
                nodeName
                podPhase
            }
        }
    '''

    TASK_RENDERED_TEMPLATES = '''
        availability
        taskId
        taskRunIndex
        sections {
            key
            value
            valueType
        }
    '''

    TASK_LOG_CHUNK = '''
        availability
        taskId
        taskRunIndex
        attempt
        content
        nextCursor
        hasMore
        isComplete
        metadata {
            lineCount
            sizeBytes
            startedAt
            endedAt
        }
    '''

    TASK_LOG_DOWNLOAD = '''
        availability
        taskId
        taskRunIndex
        attempt
        content
        downloadFilename
        lineCount
        isTail
    '''

    ACTIVITY_PAGE = f'''
        jobs {{
            {ACTIVITY}
        }}
        next
        totalCount
    '''

    ACTIVITY_HISTORY_PAGE = f'''
        jobHistories {{
            {ACTIVITY_HISTORY}
        }}
        next
        totalCount
    '''


class Queries:
    '''
    Queries for activities
    '''

    GET_ACTIVITIES = {
        "name": "jobs",
        "query": f'''
            query jobs(
                $filter: JobFilter,
                $cursor: String,
                $length: Int
                $orderBy: JobOrderBy
            ) {{
                jobs(
                    filter: $filter,
                    cursor: $cursor,
                    length: $length,
                    orderBy: $orderBy
                ) {{
                    {Schemas.ACTIVITY_PAGE}
                }}
            }}
        ''',
        "variables": get_activities_params,
    }

    GET_ACTIVITY = {
        "name": "job",
        "query": f'''
            query job(
                $name: String,
                $id: ID
            ) {{
                job(name: $name, id: $id) {{
                    {Schemas.ACTIVITY}
                }}
            }}
        ''',
        "variables": get_activity_params,
    }

    GET_ACTIVITY_HISTORY = {
        "name": "jobHistory",
        "query": f'''
            query jobHistory(
                $dataset_id: ID,
                $job_history_id: ID!
            ) {{
                jobHistory(datasetId: $dataset_id, id: $job_history_id) {{
                    {Schemas.ACTIVITY_HISTORY}
                }}
            }}
        ''',
        "variables": get_activity_history_params,
    }

    GET_ACTIVITY_HISTORIES = {
        "name": "jobHistories",
        "query": f'''
            query jobHistories(
                $datasetId: ID!,
                $filter: JobHistoryFilter,
                $orderBy: JobHistoryOrderBy,
                $cursor: String,
                $length: Int
            ) {{
                jobHistories(
                    datasetId: $datasetId,
                    filter: $filter,
                    orderBy: $orderBy,
                    cursor: $cursor,
                    length: $length
                ) {{
                    {Schemas.ACTIVITY_HISTORY_PAGE}
                }}
            }}
        ''',
        "variables": get_activity_histories_params,
    }

    GET_ACTIVITY_HISTORY_TASK_MONITORING = {
        "name": "jobHistoryTaskMonitoring",
        "query": f'''
            query jobHistoryTaskMonitoring(
                $input: JobHistoryTaskMonitoringInput!
            ) {{
                jobHistoryTaskMonitoring(input: $input) {{
                    {Schemas.TASK_MONITORING}
                }}
            }}
        ''',
        "variables": get_activity_history_task_monitoring_params,
    }

    GET_ACTIVITY_HISTORY_TASK_DETAIL = {
        "name": "jobHistoryTaskDetail",
        "query": f'''
            query jobHistoryTaskDetail(
                $input: JobHistoryTaskDetailInput!
            ) {{
                jobHistoryTaskDetail(input: $input) {{
                    {Schemas.TASK_DETAIL}
                }}
            }}
        ''',
        "variables": get_activity_history_task_detail_params,
    }

    GET_ACTIVITY_HISTORY_TASK_RENDERED_TEMPLATES = {
        "name": "jobHistoryTaskRenderedTemplates",
        "query": f'''
            query jobHistoryTaskRenderedTemplates(
                $input: JobHistoryTaskRenderedTemplatesInput!
            ) {{
                jobHistoryTaskRenderedTemplates(input: $input) {{
                    {Schemas.TASK_RENDERED_TEMPLATES}
                }}
            }}
        ''',
        "variables": get_activity_history_task_rendered_templates_params,
    }

    GET_ACTIVITY_HISTORY_TASK_LOG = {
        "name": "jobHistoryTaskLog",
        "query": f'''
            query jobHistoryTaskLog(
                $input: JobHistoryTaskLogInput!
            ) {{
                jobHistoryTaskLog(input: $input) {{
                    {Schemas.TASK_LOG_CHUNK}
                }}
            }}
        ''',
        "variables": get_activity_history_task_log_params,
    }

    GET_ACTIVITY_HISTORY_TASK_LOG_DOWNLOAD = {
        "name": "jobHistoryTaskLogDownload",
        "query": f'''
            query jobHistoryTaskLogDownload(
                $input: JobHistoryTaskLogDownloadInput!
            ) {{
                jobHistoryTaskLogDownload(input: $input) {{
                    {Schemas.TASK_LOG_DOWNLOAD}
                }}
            }}
        ''',
        "variables": get_activity_history_task_log_download_params,
    }

    CREATE_ACTIVITY = {
        "name": "createJob",
        "query": f'''
            mutation createJob(
                $datasetId: ID,
                $type: String!,
                $name: String!,
                $description: String,
                
                $progressSchema: [JobProgressSchemaInput!],
                $parameterSchema: [JobParameterSchemaInput!],
                $settings: JSONObject,
                $meta: JSONObject
            ) {{
                createJob(
                    datasetId: $datasetId,
                    type: $type,
                    name: $name,
                    description: $description,
                    progressSchema: $progressSchema,
                    parameterSchema: $parameterSchema,
                    settings: $settings,
                    meta: $meta
                ) {{
                    {Schemas.ACTIVITY}
                }}
            }}
        ''',
        "variables": create_activity_params,
    }

    UPDATE_ACTIVITY = {
        "name": "updateJob",
        "query": f'''
            mutation updateJob(
                $id: ID!,
                $type: String,
                $name: String,
                $description: String,
                $progressSchema: [JobProgressSchemaInput!],
                $parameterSchema: [JobParameterSchemaInput!],
                $settings: JSONObject,
                $meta: JSONObject
            ) {{
                updateJob(
                    id: $id,
                    type: $type,
                    name: $name,
                    description: $description,
                    progressSchema: $progressSchema,
                    parameterSchema: $parameterSchema,
                    settings: $settings,
                    meta: $meta
                ) {{
                    {Schemas.ACTIVITY}
                }}
            }}
        ''',
        "variables": update_activity_params,
    }

    DELETE_ACTIVITY = {
        "name": "deleteJob",
        "query": '''
            mutation deleteJob(
                $id: ID!
            ) {
                deleteJob(id: $id)
            }
        ''',
        "variables": delete_activity_params,
    }

    START_ACTIVITY = {
        "name": "startJob",
        "query": f'''
            mutation startJob(
                $id: ID,
                $jobType: String,

                $datasetId: ID,
                $sliceId: ID,
                $parameters: JSONObject,
                $progress: JSONObject,
                $meta: JSONObject
            ) {{
                startJob(
                    id: $id,
                    jobType: $jobType,
                    datasetId: $datasetId,
                    sliceId: $sliceId,
                    parameters: $parameters,
                    progress: $progress,
                    meta: $meta
                ) {{
                    {Schemas.ACTIVITY_HISTORY}
                }}
            }}
        ''',
        "variables": start_activity_params,
    }

    UPDATE_ACTIVITY_HISTORY = {
        "name": "updateJobHistory",
        "query": f'''
            mutation updateJobHistory(
                $id: ID!,
                $status: JobStatus,
                $progress: JSONObject,
                $meta: JSONObject
            ) {{
                updateJobHistory(
                    id: $id,
                    status: $status,
                    progress: $progress,
                    meta: $meta
                ) {{
                    {Schemas.ACTIVITY_HISTORY}
                }}
            }}
        ''',
        "variables": update_activity_history_params,
    }


def _activity_history_variables(job_variables: dict) -> dict:
    """``jobHistory`` variables as ``activityHistory`` variables."""
    return {
        "datasetId": job_variables["dataset_id"],
        "id": job_variables["job_history_id"],
    }


def _activity_histories_variables(job_variables: dict) -> dict:
    """``jobHistories`` variables as ``activityHistories`` variables (``jobIdIn`` is ``activityIdIn``)."""
    variables = dict(job_variables)
    filter_ = variables.get("filter")
    if isinstance(filter_, dict):
        filter_ = dict(filter_)
        for part in ("must", "not"):
            options = filter_.get(part)
            if isinstance(options, dict) and "jobIdIn" in options:
                options = dict(options)
                options["activityIdIn"] = options.pop("jobIdIn")
                filter_[part] = options
        variables["filter"] = filter_
    return variables


def _start_activity_variables(job_variables: dict) -> dict:
    """``startJob`` variables as ``startActivity`` variables (``jobType`` is ``activityType``)."""
    variables = dict(job_variables)
    if "jobType" in variables:
        variables["activityType"] = variables.pop("jobType")
    return variables


def _same_variables(job_variables: dict) -> dict:
    return dict(job_variables)


def _task_variables(job_variables: dict) -> dict:
    """``jobHistoryTask*`` variables as ``activityHistoryTask*`` variables (``jobHistoryId`` is ``activityHistoryId``)."""
    variables = dict(job_variables)
    input_ = variables.get("input")
    if isinstance(input_, dict) and "jobHistoryId" in input_:
        input_ = dict(input_)
        variables["input"] = {"activityHistoryId": input_.pop("jobHistoryId"), **input_}
    return variables


class ActivityApiSchemas:
    """Selections for the Activity API.

    ``jobId: activityId`` puts the run's activity ID where the job API puts
    it, so ``ActivityHistory.activity_id`` is filled the same way.
    """
    ACTIVITY = Schemas.ACTIVITY
    TASK_MONITORING = Schemas.TASK_MONITORING
    TASK_DETAIL = Schemas.TASK_DETAIL
    TASK_RENDERED_TEMPLATES = Schemas.TASK_RENDERED_TEMPLATES
    TASK_LOG_CHUNK = Schemas.TASK_LOG_CHUNK
    TASK_LOG_DOWNLOAD = Schemas.TASK_LOG_DOWNLOAD
    ACTIVITY_HISTORY = '''
        id
        jobId: activityId
        status
        datasetId
        parameters
        progress
        createdAt
        createdBy
        updatedAt
        updatedBy
        meta
    '''

    ACTIVITY_PAGE = f'''
        activities {{
            {ACTIVITY}
        }}
        next
        totalCount
    '''

    ACTIVITY_HISTORY_PAGE = f'''
        activityHistories {{
            {ACTIVITY_HISTORY}
        }}
        next
        totalCount
    '''


class ActivityApiQueries:
    '''
    The Activity API counterparts of ``Queries`` for servers that have it.

    Each ``from_job_variables`` turns the variables ``Queries`` builds (and
    checks) for the job API into the variables of the Activity document.
    The Activity API has no counterpart of createJob, updateJob or deleteJob yet.
    '''

    GET_ACTIVITIES = {
        "name": "activities",
        "items": "activities",
        "query": f'''
            query activities(
                $filter: ActivityFilter,
                $cursor: String,
                $length: Int
                $orderBy: ActivityOrderBy
            ) {{
                activities(
                    filter: $filter,
                    cursor: $cursor,
                    length: $length,
                    orderBy: $orderBy
                ) {{
                    {ActivityApiSchemas.ACTIVITY_PAGE}
                }}
            }}
        ''',
        "from_job_variables": _same_variables,
    }

    GET_ACTIVITY = {
        "name": "activity",
        "query": f'''
            query activity(
                $name: String,
                $id: ID
            ) {{
                activity(name: $name, id: $id) {{
                    {ActivityApiSchemas.ACTIVITY}
                }}
            }}
        ''',
        "from_job_variables": _same_variables,
    }

    GET_ACTIVITY_HISTORY = {
        "name": "activityHistory",
        "query": f'''
            query activityHistory(
                $datasetId: ID,
                $id: ID!
            ) {{
                activityHistory(datasetId: $datasetId, id: $id) {{
                    {ActivityApiSchemas.ACTIVITY_HISTORY}
                }}
            }}
        ''',
        "from_job_variables": _activity_history_variables,
    }

    GET_ACTIVITY_HISTORIES = {
        "name": "activityHistories",
        "items": "activityHistories",
        "query": f'''
            query activityHistories(
                $datasetId: ID!,
                $filter: ActivityHistoryFilter,
                $orderBy: ActivityHistoryOrderBy,
                $cursor: String,
                $length: Int
            ) {{
                activityHistories(
                    datasetId: $datasetId,
                    filter: $filter,
                    orderBy: $orderBy,
                    cursor: $cursor,
                    length: $length
                ) {{
                    {ActivityApiSchemas.ACTIVITY_HISTORY_PAGE}
                }}
            }}
        ''',
        "from_job_variables": _activity_histories_variables,
    }

    START_ACTIVITY = {
        "name": "startActivity",
        "query": f'''
            mutation startActivity(
                $id: ID,
                $activityType: String,

                $datasetId: ID,
                $sliceId: ID,
                $parameters: JSONObject,
                $progress: JSONObject,
                $meta: JSONObject
            ) {{
                startActivity(
                    id: $id,
                    activityType: $activityType,
                    datasetId: $datasetId,
                    sliceId: $sliceId,
                    parameters: $parameters,
                    progress: $progress,
                    meta: $meta
                ) {{
                    {ActivityApiSchemas.ACTIVITY_HISTORY}
                }}
            }}
        ''',
        "from_job_variables": _start_activity_variables,
    }

    UPDATE_ACTIVITY_HISTORY = {
        "name": "updateActivityHistory",
        "query": f'''
            mutation updateActivityHistory(
                $id: ID!,
                $status: ActivityStatus,
                $progress: JSONObject,
                $meta: JSONObject
            ) {{
                updateActivityHistory(
                    id: $id,
                    status: $status,
                    progress: $progress,
                    meta: $meta
                ) {{
                    {ActivityApiSchemas.ACTIVITY_HISTORY}
                }}
            }}
        ''',
        "from_job_variables": _same_variables,
    }

    GET_ACTIVITY_HISTORY_TASK_MONITORING = {
        "name": "activityHistoryTaskMonitoring",
        "query": f'''
            query activityHistoryTaskMonitoring(
                $input: ActivityHistoryTaskMonitoringInput!
            ) {{
                activityHistoryTaskMonitoring(input: $input) {{
                    {ActivityApiSchemas.TASK_MONITORING}
                }}
            }}
        ''',
        "from_job_variables": _task_variables,
    }

    GET_ACTIVITY_HISTORY_TASK_DETAIL = {
        "name": "activityHistoryTaskDetail",
        "query": f'''
            query activityHistoryTaskDetail(
                $input: ActivityHistoryTaskDetailInput!
            ) {{
                activityHistoryTaskDetail(input: $input) {{
                    {ActivityApiSchemas.TASK_DETAIL}
                }}
            }}
        ''',
        "from_job_variables": _task_variables,
    }

    GET_ACTIVITY_HISTORY_TASK_RENDERED_TEMPLATES = {
        "name": "activityHistoryTaskRenderedTemplates",
        "query": f'''
            query activityHistoryTaskRenderedTemplates(
                $input: ActivityHistoryTaskRenderedTemplatesInput!
            ) {{
                activityHistoryTaskRenderedTemplates(input: $input) {{
                    {ActivityApiSchemas.TASK_RENDERED_TEMPLATES}
                }}
            }}
        ''',
        "from_job_variables": _task_variables,
    }

    GET_ACTIVITY_HISTORY_TASK_LOG = {
        "name": "activityHistoryTaskLog",
        "query": f'''
            query activityHistoryTaskLog(
                $input: ActivityHistoryTaskLogInput!
            ) {{
                activityHistoryTaskLog(input: $input) {{
                    {ActivityApiSchemas.TASK_LOG_CHUNK}
                }}
            }}
        ''',
        "from_job_variables": _task_variables,
    }

    GET_ACTIVITY_HISTORY_TASK_LOG_DOWNLOAD = {
        "name": "activityHistoryTaskLogDownload",
        "query": f'''
            query activityHistoryTaskLogDownload(
                $input: ActivityHistoryTaskLogDownloadInput!
            ) {{
                activityHistoryTaskLogDownload(input: $input) {{
                    {ActivityApiSchemas.TASK_LOG_DOWNLOAD}
                }}
            }}
        ''',
        "from_job_variables": _task_variables,
    }
