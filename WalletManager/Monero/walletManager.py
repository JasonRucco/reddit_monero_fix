from fastapi import APIRouter, HTTPException
from WalletManager.Monero.RpcManager import WalletRPC
from pydantic import BaseModel
from typing import Optional

router = APIRouter()
w = WalletRPC()

class TransferRequest(BaseModel):
    subaddr_index: int       # was subaddressID
    dest_address: str        # was dest_id
    amount: float
    priority: int = 0

class AsyncTransferRequest(BaseModel):
    subaddr_index: int
    dest_address: str
    amount: float
    priority: int = 0

@router.get("/")
async def root():
    return {"message": "Hello World"}

@router.get("/accounts/")
async def accounts():
    return w.list_subaddresses()

@router.get("/create_address/{label}")
async def create_address(label: str):
    return w.create_address(label=label)

@router.get("/address/by_label/{label}")
async def get_address_by_label(label: str):
    for i in w.list_subaddresses():
        if i["label"] == label:
            return i
    return {"error": "Address not found"}

@router.get("/address/by_address/{address}")
async def get_address_by_address(address: str):
    for i in w.list_subaddresses():
        if i["address"] == address:
            return i
    return {"error": "Address not found"}

@router.get("/get_balance/{address}")
async def get_balance(address: int):
    return w.get_balance(address)

@router.post("/transfer")
async def transfer(req: TransferRequest):
    """
    Synchronous transfer - may block wallet for 10-20 minutes
    Use /transfer/async for non-blocking transfers
    """
    try:
        return w.transfer(req.subaddr_index, req.dest_address, req.amount, req.priority)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/transfer/async")
async def transfer_async(req: AsyncTransferRequest):
    """
    Asynchronous transfer - returns immediately with transaction ID
    Transaction is processed in background queue
    """
    try:
        return w.transfer_async(req.subaddr_index, req.dest_address, req.amount, req.priority)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/transaction/status/{transaction_id}")
async def get_transaction_status(transaction_id: str):
    """
    Check the status of an asynchronous transaction
    """
    try:
        return w.get_transaction_status(transaction_id)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/transfer/optimized")
async def transfer_optimized(req: TransferRequest):
    """
    Optimized transfer using transfer_split with minimal locking
    """
    try:
        return w.transfer_split_optimized(req.subaddr_index, req.dest_address, req.amount, req.priority)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
