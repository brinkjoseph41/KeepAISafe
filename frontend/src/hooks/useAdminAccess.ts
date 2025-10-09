import { useState, useEffect } from 'react';

interface AdminAccessResponse {
    allowed: boolean;
    client_ip: string;
    message: string;
}

interface UseAdminAccessReturn {
    hasAccess: boolean | null;
    clientIP: string;
    isLoading: boolean;
    checkAccess: () => Promise<void>;
}

export const useAdminAccess = (): UseAdminAccessReturn => {
    const [hasAccess, setHasAccess] = useState<boolean | null>(null);
    const [clientIP, setClientIP] = useState<string>('');
    const [isLoading, setIsLoading] = useState(true);

    const checkAccess = async () => {
        try {
            setIsLoading(true);
            const response = await fetch(`http://${window.location.hostname}:8800/admin/check-access`);
            const data: AdminAccessResponse = await response.json();

            setHasAccess(data.allowed);
            setClientIP(data.client_ip);
        } catch (error) {
            console.error('Error checking admin access:', error);
            setHasAccess(false);
            setClientIP('');
        } finally {
            setIsLoading(false);
        }
    };

    useEffect(() => {
        checkAccess();
    }, []);

    return {
        hasAccess,
        clientIP,
        isLoading,
        checkAccess,
    };
};
