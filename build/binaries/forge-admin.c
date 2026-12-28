/*
 * forge-admin.c
 * ForgeRoot internal restore-queue processor.
 *
 * The `forge` service account owns build artifacts under
 * /var/lib/forge/artifacts/, but artifacts are sometimes produced by
 * other pipeline stages running as different local accounts, so plain
 * `forge` can't always read/restore them on its own. forge-admin is a
 * small helper that `forge` can queue requests for; it is granted
 * CAP_DAC_OVERRIDE (instead of full root/setuid) so it can read/write
 * across those ownership boundaries while doing nothing else
 * privileged.
 *
 * Invoked periodically (not interactively) by forge-admin-queue.timer,
 * running as root with the capability bounded by systemd's
 * AmbientCapabilities=.
 *
 * Build:  gcc -O2 -Wall -o forge-admin forge-admin.c
 * Deploy: setcap cap_dac_override+ep /usr/local/bin/forge-admin
 */
#include <dirent.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>

#define QUEUE_DIR  "/var/lib/forge/restore-queue"
#define SRC_PREFIX "/var/lib/forge/artifacts/"
#define DST_PREFIX "/var/lib/forge/restore/"
#define LINE_MAX_LEN 1024

static int starts_with(const char *s, const char *prefix) {
    return strncmp(s, prefix, strlen(prefix)) == 0;
}

static int copy_file(const char *src, const char *dst) {
    FILE *in = fopen(src, "rb");
    if (!in) { perror("[forge-admin] fopen src"); return -1; }

    FILE *out = fopen(dst, "wb");
    if (!out) { perror("[forge-admin] fopen dst"); fclose(in); return -1; }

    char buf[8192];
    size_t n;
    while ((n = fread(buf, 1, sizeof(buf), in)) > 0) {
        fwrite(buf, 1, n, out);
    }
    fclose(in);
    fclose(out);
    return 0;
}

static void process_request(const char *path) {
    FILE *f = fopen(path, "r");
    if (!f) return;

    char source[LINE_MAX_LEN] = {0};
    char dest[LINE_MAX_LEN]   = {0};
    char action[LINE_MAX_LEN] = {0};
    char line[LINE_MAX_LEN];

    while (fgets(line, sizeof(line), f)) {
        line[strcspn(line, "\r\n")] = 0;
        if (strncmp(line, "ACTION=", 7) == 0)
            strncpy(action, line + 7, sizeof(action) - 1);
        else if (strncmp(line, "SOURCE=", 7) == 0)
            strncpy(source, line + 7, sizeof(source) - 1);
        else if (strncmp(line, "DEST=", 5) == 0)
            strncpy(dest, line + 5, sizeof(dest) - 1);
    }
    fclose(f);

    if (strcmp(action, "restore") != 0) {
        fprintf(stderr, "[forge-admin] unsupported action: %s\n", action);
        return;
    }

    /*
     * Sandbox check: both paths must fall under their expected
     * directories. This only validates the literal path string -- it
     * does not canonicalize (realpath) either path first, so a
     * symlink planted inside an allowed directory still passes this
     * check even though the actual I/O below will follow it outside
     * the sandbox.
     */
    if (!starts_with(source, SRC_PREFIX)) {
        fprintf(stderr, "[forge-admin] rejected source outside sandbox: %s\n", source);
        return;
    }
    if (!starts_with(dest, DST_PREFIX)) {
        fprintf(stderr, "[forge-admin] rejected dest outside sandbox: %s\n", dest);
        return;
    }

    printf("[forge-admin] restoring %s -> %s\n", source, dest);
    if (copy_file(source, dest) == 0) {
        printf("[forge-admin] restore complete\n");
    }
}

int main(int argc, char **argv) {
    if (argc < 2 || strcmp(argv[1], "--process-queue") != 0) {
        fprintf(stderr, "usage: %s --process-queue\n", argv[0]);
        return 1;
    }

    DIR *d = opendir(QUEUE_DIR);
    if (!d) { perror("[forge-admin] opendir"); return 1; }

    struct dirent *entry;
    char fullpath[2048];
    while ((entry = readdir(d)) != NULL) {
        if (entry->d_name[0] == '.') continue;

        size_t len = strlen(entry->d_name);
        if (len < 4 || strcmp(entry->d_name + len - 4, ".req") != 0) continue;

        snprintf(fullpath, sizeof(fullpath), "%s/%s", QUEUE_DIR, entry->d_name);
        process_request(fullpath);
        unlink(fullpath);
    }
    closedir(d);
    return 0;
}
