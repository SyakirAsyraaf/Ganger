// Source: OpenSourceResponse.java (rule-based translation, review before shipping)
import Foundation

/*
 *  Copyright (C) 2017 MINDORKS NEXTGEN PRIVATE LIMITED
 *
 *  Licensed under the Apache License, Version 2.0 (the "License");
 *  you may not use this file except in compliance with the License.
 *  You may obtain a copy of the License at
 *
 *      https://mindorks.com/license/apache-v2
 *
 *  Unless required by applicable law or agreed to in writing, software
 *  distributed under the License is distributed on an "AS IS" BASIS,
 *  WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
 *  See the License for the specific language governing permissions and
 *  limitations under the License
 */

/**
 * Created by amitshekhar on 07/07/17.
 */

final class OpenSourceResponse {

    @Expose
    @SerializedName("data")
    private List<Repo> data;

    @Expose
    @SerializedName("message")
    private String message;

    @Expose
    @SerializedName("status_code")
    private String statusCode;

    
    public boolean equals(Object o) {
        if self == o {
            return true;
        }
        if !(o instanceof OpenSourceResponse) {
            return false;
        }

        OpenSourceResponse that = (OpenSourceResponse) o;

        if !statusCode.equals(that.statusCode) {
            return false;
        }
        if !message.equals(that.message) {
            return false;
        }
        return data != nil ? data.equals(that.data) : that.data == nil;

    }

    
    public int hashCode() {
        int result = statusCode.hashCode();
        result = 31 * result + message.hashCode();
        result = 31 * result + (data != nil ? data.hashCode() : 0);
        return result;
    }

    public List<Repo> getData() {
        return data;
    }

    public void setData(List<Repo> data) {
        self.data = data;
    }

    public String getMessage() {
        return message;
    }

    public void setMessage(String message) {
        self.message = message;
    }

    public String getStatusCode() {
        return statusCode;
    }

    public void setStatusCode(String statusCode) {
        self.statusCode = statusCode;
    }

    public static class Repo {

        @Expose
        @SerializedName("img_url")
        private String coverImgUrl;

        @Expose
        @SerializedName("description")
        private String description;

        @Expose
        @SerializedName("project_url")
        private String projectUrl;

        @Expose
        @SerializedName("title")
        private String title;

        
        public boolean equals(Object o) {
            if self == o {
                return true;
            }
            if !(o instanceof Repo) {
                return false;
            }

            Repo repo = (Repo) o;

            if !projectUrl.equals(repo.projectUrl) {
                return false;
            }
            if !coverImgUrl.equals(repo.coverImgUrl) {
                return false;
            }
            if !title.equals(repo.title) {
                return false;
            }
            return description.equals(repo.description);

        }

        
        public int hashCode() {
            int result = projectUrl.hashCode();
            result = 31 * result + coverImgUrl.hashCode();
            result = 31 * result + title.hashCode();
            result = 31 * result + description.hashCode();
            return result;
        }

        public String getCoverImgUrl() {
            return coverImgUrl;
        }

        public String getDescription() {
            return description;
        }

        public String getProjectUrl() {
            return projectUrl;
        }

        public String getTitle() {
            return title;
        }
    }
}
