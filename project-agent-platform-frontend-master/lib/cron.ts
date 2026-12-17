import { apiRequest } from "./api";

export interface CronJob {
  id: number;
  title: string;
  description: string;
  cron_expression: string;
  user_timezone: string;
  is_active: boolean;
  next_run: string;
  last_run: string;
}

export const fetchCronJobs = async (organizationId: string): Promise<CronJob[]> => {
  return await apiRequest("/cron/", {
    method: "GET",
    organizationId,
  });
};

export const createCronJob = async (
  organizationId: string,
  payload: { title: string; description: string; cron_expression: string; timezone: string }
) => {
  return await apiRequest("/cron/", {
    method: "POST",
    organizationId,
    body: JSON.stringify(payload),
  });
};

export const deleteCronJob = async (organizationId: string, jobId: number) => {
  return await apiRequest(`/cron/${jobId}`, {
    method: "DELETE",
    organizationId,
  });
};
