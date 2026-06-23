import json
import logging
import uuid
from datetime import datetime, timezone

import httpx

from app.adapters.base import DeviceAdapter, DeviceEvent, SyncResult
from app.core.config import settings

logger = logging.getLogger("hik-access")


class HikvisionAdapter(DeviceAdapter):
    def __init__(self):
        scheme = "https" if settings.device_use_https else "http"
        self.base = f"{scheme}://{settings.device_host}:{settings.device_port}"
        self._device_username = settings.device_username
        self._device_password = settings.device_password
        self.serial = settings.device_serial

    async def _request(self, method: str, path: str, **kwargs) -> tuple[int, str]:
        body = kwargs.pop("content", None)
        headers = kwargs.pop("headers", {})
        url = f"{self.base}{path}"
        timeout = kwargs.pop("timeout", 10)
        auth = httpx.DigestAuth(self._device_username, self._device_password)
        async with httpx.AsyncClient(verify=False, timeout=timeout) as client:
            if isinstance(body, dict):
                r = await client.request(method, url, json=body, headers=headers, auth=auth)
            else:
                r = await client.request(method, url, content=body, headers=headers, auth=auth)
            if "badJsonContent" in r.text and "no message body" in r.text:
                auth = httpx.DigestAuth(self._device_username, self._device_password)
                if isinstance(body, dict):
                    r = await client.request(method, url, json=body, headers=headers, auth=auth)
                else:
                    r = await client.request(method, url, content=body, headers=headers, auth=auth)
            return r.status_code, r.text

    def _user_info_body(self, employee_number: str, full_name: str = "",
                        card_number: str | None = None,
                        validity_start: str | None = None,
                        validity_end: str | None = None) -> dict:
        info = {
            "employeeNo": employee_number,
            "name": full_name or employee_number,
            "userType": "normal",
            "doorRight": "1",
            "RightPlan": [{"doorNo": 1, "planTemplateNo": "1"}],
            "Valid": {
                "enable": True,
                "beginTime": validity_start or datetime.now(timezone.utc).strftime("%Y-%m-%dT00:00:00"),
                "endTime": validity_end or "2036-12-31T23:59:59",
                "timeType": "local",
            }
        }
        if card_number:
            info["cardNo"] = card_number
        return {"UserInfo": info}

    async def get_health(self) -> dict:
        if not settings.device_host:
            return {"online": False, "message": "Device not configured"}
        try:
            status, text = await self._request("GET", "/ISAPI/System/deviceInfo")
            return {"online": status == 200, "message": "OK" if status == 200 else f"HTTP {status}"}
        except Exception as e:
            return {"online": False, "message": str(e)}

    async def fetch_events(self, last_event_id: str | None = None) -> list[DeviceEvent]:
        events = []
        try:
            search_id = "poll_" + uuid.uuid4().hex[:8]
            page_size = 100
            status, text = await self._request("POST", "/ISAPI/AccessControl/AcsEvent?format=json",
                content={"AcsEventCond": {"searchID": search_id, "searchResultPosition": 0, "maxResults": 1,
                    "major": 0, "minor": 0, "startTime": "2024-01-01T00:00:00Z", "endTime": "2030-12-31T23:59:59Z"}},
                headers={"Content-Type": "application/json"})
            total = json.loads(text).get("AcsEvent", {}).get("totalMatches", 0) if status == 200 else 0
            if total == 0:
                return events
            position = max(0, total - page_size)
            while position < total:
                body = {"AcsEventCond": {"searchID": search_id, "searchResultPosition": position,
                    "maxResults": page_size, "major": 0, "minor": 0,
                    "startTime": "2024-01-01T00:00:00Z", "endTime": "2030-12-31T23:59:59Z"}}
                status, text = await self._request("POST", "/ISAPI/AccessControl/AcsEvent?format=json",
                                                   content=body, headers={"Content-Type": "application/json"})
                if status != 200:
                    break
                info_list = json.loads(text).get("AcsEvent", {}).get("InfoList", [])
                if not info_list:
                    break
                for item in info_list:
                    emp_no = item.get("employeeNoString") or item.get("employeeNo", "")
                    if not emp_no:
                        continue
                    minor = item.get("minor", 0)
                    if minor not in (38, 75):
                        continue
                    major = item.get("major", 0)
                    verify_mode = item.get("currentVerifyMode", "unknown")
                    events.append(DeviceEvent(
                        employee_number=emp_no,
                        event_type=f"access_{major}_{minor}",
                        method=verify_mode,
                        timestamp=item.get("time", datetime.utcnow().isoformat()),
                        device_serial=self.serial,
                        event_id=f"{self.serial}:{item.get('serialNo', 0)}",
                    ))
                position += len(info_list)
        except Exception:
            pass
        return events

    async def create_person(self, employee_number: str, full_name: str) -> bool:
        try:
            body = self._user_info_body(employee_number, full_name)
            status, text = await self._request("POST", "/ISAPI/AccessControl/UserInfo/Record?format=json",
                                               content=body, headers={"Content-Type": "application/json"})
            if status == 200:
                logger.info("Created person %s on device", employee_number)
                return True
            logger.warning("Create person %s: HTTP %s - %s", employee_number, status, text[:300])
        except Exception as e:
            logger.warning("Create person %s error: %s", employee_number, e)
        return False

    async def update_person(self, employee_number: str, full_name: str, card_number: str | None = None,
                             validity_start: str | None = None, validity_end: str | None = None) -> bool:
        try:
            body = self._user_info_body(employee_number, full_name, card_number, validity_start, validity_end)
            status, text = await self._request("PUT", "/ISAPI/AccessControl/UserInfo/Modify?format=json",
                                               content=body, headers={"Content-Type": "application/json"})
            if status == 200:
                logger.info("Updated person %s on device", employee_number)
                return True
            logger.warning("Update person %s: HTTP %s - %s", employee_number, status, text[:300])
        except Exception as e:
            logger.warning("Update person %s error: %s", employee_number, e)
        return False

    async def delete_person(self, employee_number: str) -> bool:
        try:
            body = {"UserInfoDelCond": {"EmployeeNoList": [{"employeeNo": employee_number}]}}
            status, text = await self._request("PUT", "/ISAPI/AccessControl/UserInfo/Delete?format=json",
                                               content=body, headers={"Content-Type": "application/json"})
            if status == 200:
                logger.info("Deleted person %s from device", employee_number)
                return True
            logger.warning("Delete person %s: HTTP %s - %s", employee_number, status, text[:300])
        except Exception as e:
            logger.warning("Delete person %s error: %s", employee_number, e)
        return False

    async def set_card(self, employee_number: str, card_number: str) -> bool:
        body = self._user_info_body(employee_number, card_number=card_number)
        status, text = await self._request("PUT", "/ISAPI/AccessControl/UserInfo/Modify?format=json",
                                           content=body, headers={"Content-Type": "application/json"})
        if status == 200:
            logger.info("Set card %s for %s", card_number, employee_number)
            return True
        logger.warning("Set card %s for %s: HTTP %s - %s", card_number, employee_number, status, text[:300])
        return False

    async def upload_face(self, employee_number: str, image_bytes: bytes = b"", face_url: str | None = None) -> bool:
        try:
            body = {
                "faceURL": face_url or f"http://{settings.device_face_url_host}/uploads/faces/{employee_number}.jpg",
                "faceLibType": "blackFD",
                "FDID": "1",
                "FPID": employee_number,
            }
            status, text = await self._request("POST", "/ISAPI/Intelligent/FDLib/FaceDataRecord?format=json",
                                               content=body, headers={"Content-Type": "application/json"})
            if status == 200:
                logger.info("Uploaded face for %s", employee_number)
                return True
            logger.warning("Upload face %s: HTTP %s - %s", employee_number, status, text[:300])
        except Exception as e:
            logger.warning("Upload face %s error: %s", employee_number, e)
        return False

    async def delete_face(self, employee_number: str) -> bool:
        try:
            body = {"FaceDataDelCond": {"employeeNo": employee_number}}
            status, text = await self._request("POST", "/ISAPI/Intelligent/FDLib/FaceDataDelete?format=json",
                                               content=body, headers={"Content-Type": "application/json"})
            if status == 200:
                logger.info("Deleted face for %s", employee_number)
                return True
            logger.warning("Delete face %s: HTTP %s - %s", employee_number, status, text[:300])
        except Exception as e:
            logger.warning("Delete face %s error: %s", employee_number, e)
        return False

    async def set_validity(self, employee_number: str, start: str | None, end: str | None) -> bool:
        return await self.update_person(employee_number, "", validity_start=start, validity_end=end)

    async def fetch_persons(self) -> list[dict]:
        try:
            search_id = "search_" + uuid.uuid4().hex[:8]
            body = {
                "UserInfoSearchCond": {
                    "searchID": search_id,
                    "searchResultPosition": 0,
                    "maxResults": 1000,
                }
            }
            status, text = await self._request("POST", "/ISAPI/AccessControl/UserInfo/Search?format=json",
                                               content=body, headers={"Content-Type": "application/json"})
            if status == 200:
                data = json.loads(text)
                search = data.get("UserInfoSearch", data)
                users = search.get("UserInfo", [])
                if isinstance(users, dict):
                    users = [users]
                logger.info("Fetched %d users from device", len(users))
                return users
            logger.warning("Fetch persons: HTTP %s - %s", status, text[:300])
        except Exception as e:
            logger.warning("Fetch persons error: %s", e)
        return []
