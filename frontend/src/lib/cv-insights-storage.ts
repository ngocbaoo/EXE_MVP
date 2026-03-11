import { CVProfile } from "@/types/cv";

const CV_PROFILE_STORAGE_PREFIX = "cv_profile::";

const getStorageKey = (sessionId: string) => `${CV_PROFILE_STORAGE_PREFIX}${sessionId}`;

export const saveCvProfileForSession = (sessionId: string, profile: CVProfile): void => {
    if (typeof window === "undefined") {
        return;
    }
    try {
        window.sessionStorage.setItem(getStorageKey(sessionId), JSON.stringify(profile));
    } catch (error) {
        console.warn("Failed to persist CV profile to sessionStorage", error);
    }
};

export const loadCvProfileForSession = (sessionId: string): CVProfile | null => {
    if (typeof window === "undefined") {
        return null;
    }
    try {
        const raw = window.sessionStorage.getItem(getStorageKey(sessionId));
        if (!raw) {
            return null;
        }
        const parsed = JSON.parse(raw);
        if (!parsed || typeof parsed !== "object") {
            return null;
        }
        return parsed as CVProfile;
    } catch (error) {
        console.warn("Failed to load CV profile from sessionStorage", error);
        return null;
    }
};

export const clearCvProfileForSession = (sessionId: string): void => {
    if (typeof window === "undefined") {
        return;
    }
    try {
        window.sessionStorage.removeItem(getStorageKey(sessionId));
    } catch (error) {
        console.warn("Failed to clear CV profile from sessionStorage", error);
    }
};
