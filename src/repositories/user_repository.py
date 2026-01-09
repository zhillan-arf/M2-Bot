"""User repository for unified cross-platform identity management."""
import secrets
from datetime import datetime, timedelta
from typing import Optional, Literal
from src.clients.database.db_factory import get_db_client
from src.utils.nanoid import generate_id

Platform = Literal["discord", "telegram"]


class UserRepository:
    """Repository for managing unified user identities across platforms."""
    
    # Link codes expire after 10 minutes
    LINK_CODE_EXPIRY_MINUTES = 10
    
    def __init__(self):
        self.db = get_db_client()
    
    def get_or_create_user(self, platform: Platform, platform_user_id: str) -> str:
        """Get unified user ID for a platform user, creating if necessary.
        
        Args:
            platform: The platform ('discord' or 'telegram')
            platform_user_id: The platform-specific user ID
            
        Returns:
            The unified user ID
        """
        # Check if user already exists for this platform
        result = (
            self.db.table("user_platforms")
            .select("user_id")
            .eq("platform", platform)
            .eq("platform_user_id", platform_user_id)
            .execute()
        )
        
        if result.data:
            return result.data[0]["user_id"]
        
        # Create new unified user
        user_id = generate_id()
        
        # Insert into users table
        self.db.table("users").insert({
            "id": user_id,
            "created_at": datetime.now().isoformat(),
        }).execute()
        
        # Link platform to user
        self.db.table("user_platforms").insert({
            "user_id": user_id,
            "platform": platform,
            "platform_user_id": platform_user_id,
            "linked_at": datetime.now().isoformat(),
        }).execute()
        
        return user_id
    
    def generate_link_code(self, platform: Platform, platform_user_id: str) -> str:
        """Generate a code to link another platform account.
        
        Args:
            platform: The platform of the user generating the code
            platform_user_id: The platform-specific user ID
            
        Returns:
            A 6-character alphanumeric link code
        """
        # Get or create the user first
        user_id = self.get_or_create_user(platform, platform_user_id)
        
        # Generate a short, easy-to-type code
        code = secrets.token_hex(3).upper()  # 6 hex characters
        
        # Set expiry time
        expires_at = datetime.now() + timedelta(minutes=self.LINK_CODE_EXPIRY_MINUTES)
        
        # Store the code
        self.db.table("user_link_codes").insert({
            "code": code,
            "user_id": user_id,
            "created_at": datetime.now().isoformat(),
            "expires_at": expires_at.isoformat(),
            "used": False,
        }).execute()
        
        return code
    
    def use_link_code(self, code: str, platform: Platform, platform_user_id: str) -> Optional[str]:
        """Use a link code to link a platform account to an existing user.
        
        Args:
            code: The link code to use
            platform: The platform of the user using the code
            platform_user_id: The platform-specific user ID
            
        Returns:
            The unified user ID if successful, None if code is invalid/expired
        """
        # Find the code
        result = (
            self.db.table("user_link_codes")
            .select("user_id, expires_at, used")
            .eq("code", code.upper())
            .execute()
        )
        
        if not result.data:
            return None
        
        code_data = result.data[0]
        
        # Check if already used
        if code_data["used"]:
            return None
        
        # Check if expired
        expires_at = datetime.fromisoformat(code_data["expires_at"].replace("Z", "+00:00"))
        if datetime.now(expires_at.tzinfo) > expires_at:
            return None
        
        user_id = code_data["user_id"]
        
        # Check if this platform account is already linked to another user
        existing = (
            self.db.table("user_platforms")
            .select("user_id")
            .eq("platform", platform)
            .eq("platform_user_id", platform_user_id)
            .execute()
        )
        
        if existing.data:
            existing_user_id = existing.data[0]["user_id"]
            if existing_user_id == user_id:
                # Already linked to this user, just mark code as used
                self.db.table("user_link_codes").update({"used": True}).eq("code", code.upper()).execute()
                return user_id
            else:
                # Already linked to a different user - would need migration logic
                # For now, we don't support unlinking
                return None
        
        # Link the platform account to the user
        self.db.table("user_platforms").insert({
            "user_id": user_id,
            "platform": platform,
            "platform_user_id": platform_user_id,
            "linked_at": datetime.now().isoformat(),
        }).execute()
        
        # Mark code as used
        self.db.table("user_link_codes").update({"used": True}).eq("code", code.upper()).execute()
        
        return user_id
    
    def get_linked_platforms(self, user_id: str) -> list[dict]:
        """Get all platforms linked to a user.
        
        Args:
            user_id: The unified user ID
            
        Returns:
            List of platform info dicts with 'platform' and 'linked_at' keys
        """
        result = (
            self.db.table("user_platforms")
            .select("platform, linked_at")
            .eq("user_id", user_id)
            .execute()
        )
        
        return result.data if result.data else []
    
    def is_linked(self, platform: Platform, platform_user_id: str) -> bool:
        """Check if a platform account is linked to any user.
        
        Args:
            platform: The platform
            platform_user_id: The platform-specific user ID
            
        Returns:
            True if linked, False otherwise
        """
        result = (
            self.db.table("user_platforms")
            .select("user_id")
            .eq("platform", platform)
            .eq("platform_user_id", platform_user_id)
            .execute()
        )
        
        return bool(result.data)

