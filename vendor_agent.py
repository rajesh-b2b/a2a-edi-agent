#!/usr/bin/env python3


import json
import asyncio
import sys
from datetime import datetime
from typing import Dict, Any

# Import from official A2A Python SDK
try:
    from a2a_python import A2AServer, A2AClient, AgentCard, Task, Message, MessagePart
    from a2a_python.models import TaskStatus, MessageRole, ContentType
    
    A2A_AVAILABLE = True
except ImportError:
    print("Official A2A SDK not available. Install with:")
    print("pip install git+https://github.com/a2aproject/a2a-python")
    A2A_AVAILABLE = False
    exit(1)


class VendorAgent:
    """Independent Vendor Agent using Google's A2A protocol"""
    
    def __init__(self, vendor_name: str = "ACME Corporation", port: int = 8002):
        self.vendor_name = vendor_name
        self.port = port
        
        # Create A2A Agent Card
        self.agent_card = AgentCard(
            name=f"{vendor_name} Agent",
            description=f"Invoice processing agent for {vendor_name}",
            version="1.0.0",
            capabilities=["invoice_validation", "approval_processing"],
            endpoint=f"http://localhost:{port}"
        )
        
        # Create A2A server
        self.server = A2AServer(
            agent_card=self.agent_card,
            port=port
        )
        
        # Register handlers
        self.server.register_handler("process_invoice", self.handle_invoice)
        self.server.register_handler("default", self.handle_invoice)
    
    async def handle_invoice(self, task: Task) -> Dict[str, Any]:
        """Process invoice received from EDI agent"""
        
        print(f"{self.vendor_name} Agent: Received invoice via A2A")
        
        # Extract invoice data
        invoice_data = {}
        edi_message = ""
        
        for message in task.messages:
            for part in message.parts:
                if part.content_type == ContentType.APPLICATION_JSON:
                    invoice_data = json.loads(part.content)
                elif part.content_type == ContentType.TEXT_PLAIN:
                    edi_message = part.content
        
        print(f"Message from EDI Agent: {edi_message}")
        print(f"Invoice ID: {invoice_data.get('invoice_id', 'Unknown')}")
        print(f"Amount: ${invoice_data.get('amount', 0)}")
        
        # Vendor approves
        approval = {
            "vendor": self.vendor_name,
            "invoice_id": invoice_data.get('invoice_id'),
            "status": "approved", 
            "message": "I got your file and approve it",
            "amount": invoice_data.get('amount'),
            "approved_at": datetime.now().isoformat()
        }
        
        print(f"{self.vendor_name} Agent: APPROVING invoice {invoice_data.get('invoice_id')}")
        
        # Send approval back to EDI agent
        await self.send_approval_back(approval)
        
        return {
            "task_status": TaskStatus.COMPLETED,
            "result": approval
        }
    
    async def send_approval_back(self, approval: Dict[str, Any]):
        """Send approval back to EDI agent via A2A"""
        
        try:
            # Create A2A client to communicate with EDI agent
            client = A2AClient(endpoint="http://localhost:8001")
            
            # Create approval message
            message = Message(
                role=MessageRole.USER,
                parts=[
                    MessagePart(
                        content_type=ContentType.TEXT_PLAIN,
                        content="I got your file and approve it"
                    ),
                    MessagePart(
                        content_type=ContentType.APPLICATION_JSON, 
                        content=json.dumps(approval, indent=2)
                    )
                ]
            )
            
            # Create A2A task
            task = Task(
                id=f"approval_{int(datetime.now().timestamp())}",
                messages=[message],
                status=TaskStatus.PENDING
            )
            
            # Send via A2A protocol
            print(f"{self.vendor_name} Agent: Sending approval back to EDI agent...")
            response = await client.send_task(task)
            
            if response and response.status == TaskStatus.COMPLETED:
                print(f"{self.vendor_name} Agent: Approval sent successfully")
            else:
                print(f"{self.vendor_name} Agent: Failed to send approval")
                
        except Exception as e:
            print(f"{self.vendor_name} Agent: Error sending approval: {e}")
    
    async def start_server(self):
        """Start the vendor A2A server"""
        print(f"Starting {self.vendor_name} Agent on port {self.port}")
        print(f"A2A Agent Card: http://localhost:{self.port}/.well-known/agent.json")
        print(f"A2A Tasks: http://localhost:{self.port}/tasks/send")
        print(f"Ready to receive invoices from EDI agents...")
        
        await self.server.start()


async def main():
    """Main entry point"""
    
    # Get vendor name from command line
    vendor_name = sys.argv[1] if len(sys.argv) > 1 else "ACME Corporation"
    port = int(sys.argv[2]) if len(sys.argv) > 2 else 8002
    
    # Create and start vendor agent
    vendor = VendorAgent(vendor_name, port)
    await vendor.start_server()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\nVendor Agent shutting down...")