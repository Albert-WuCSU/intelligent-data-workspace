"""Business query entrypoints: explicit paid planning and explicit confirmed execution."""
from fastapi import APIRouter,Depends,Request
from .auth import identity,PublicError
from .contracts import AuthContext
from .agent_contracts import AgentRequest,AgentConfirm,AgentClarify,AgentTask,AgentTasks,AgentCapabilities
router=APIRouter(prefix='/api/v1/agent',tags=['agent'])

def service(request,auth):
    from .model_routes import authorize
    authorize(auth)
    value=request.app.state.agent
    if value is None:raise PublicError(503,'AGENT_NOT_CONFIGURED','当前服务未启用受控问数，请加载合法本机开发配置。')
    return value

@router.get('/capabilities',response_model=AgentCapabilities)
def capabilities(request:Request,auth:AuthContext=Depends(identity)):
    agent=service(request,auth);agent.auth(auth)
    return AgentCapabilities(**agent.capabilities())
@router.post('/tasks',response_model=AgentTask)
async def start(body:AgentRequest,request:Request,auth:AuthContext=Depends(identity)):
    # async task must be scheduled on the API event loop.
    return await service(request,auth).start(auth,body)
@router.get('/tasks',response_model=AgentTasks)
def list_tasks(request:Request,auth:AuthContext=Depends(identity)):
    agent=service(request,auth);agent.auth(auth)
    return AgentTasks(tasks=agent.list(auth))
@router.get('/tasks/{id}',response_model=AgentTask)
def read(id:str,request:Request,auth:AuthContext=Depends(identity)):
    return service(request,auth).get(auth,id)
@router.post('/tasks/{id}/confirm',response_model=AgentTask)
async def confirm(id:str,body:AgentConfirm,request:Request,auth:AuthContext=Depends(identity)):
    return await service(request,auth).confirm(auth,id,body)
@router.post('/tasks/{id}/clarify',response_model=AgentTask)
async def clarify(id:str,body:AgentClarify,request:Request,auth:AuthContext=Depends(identity)):
    return await service(request,auth).clarify(auth,id,body)
@router.post('/tasks/{id}/cancel',response_model=AgentTask)
async def cancel(id:str,request:Request,auth:AuthContext=Depends(identity)):
    return await service(request,auth).cancel(auth,id)


# Session merge uses existing authorized task IDs only; no model/SQL invocation.
from .merge_tasks import MergeRequest,MergeConfirm,MergeTask

def merge_service(request,auth):
    agent=service(request,auth)
    sdk=getattr(agent,'sdk',None)
    if sdk is None:raise PublicError(409,'MERGE_UNAVAILABLE','当前引擎不支持已发布工件合并。')
    return sdk.merges

@router.post('/merges',response_model=MergeTask)
async def propose_merge(body:MergeRequest,request:Request,auth:AuthContext=Depends(identity)):
    return merge_service(request,auth).propose(auth,body)

@router.get('/merges/{id}',response_model=MergeTask)
async def read_merge(id:str,request:Request,auth:AuthContext=Depends(identity)):
    return merge_service(request,auth).read(auth,id)

@router.post('/merges/{id}/confirm',response_model=MergeTask)
async def confirm_merge(id:str,body:MergeConfirm,request:Request,auth:AuthContext=Depends(identity)):
    return await merge_service(request,auth).confirm(auth,id,body)

@router.post('/merges/{id}/cancel',response_model=MergeTask)
async def cancel_merge(id:str,request:Request,auth:AuthContext=Depends(identity)):
    return merge_service(request,auth).cancel(auth,id)


from .query_batch import BatchConfirm,BatchTask

@router.get('/batches/{id}',response_model=BatchTask)
async def read_batch(id:str,request:Request,auth:AuthContext=Depends(identity)):
    return service(request,auth).sdk.query_batches.read(auth,id)

@router.post('/batches/{id}/confirm',response_model=BatchTask)
async def confirm_batch(id:str,body:BatchConfirm,request:Request,auth:AuthContext=Depends(identity)):
    return await service(request,auth).sdk.query_batches.confirm(auth,id,body)

@router.post('/batches/{id}/cancel',response_model=BatchTask)
async def cancel_batch(id:str,request:Request,auth:AuthContext=Depends(identity)):
    return service(request,auth).sdk.query_batches.cancel(auth,id)
